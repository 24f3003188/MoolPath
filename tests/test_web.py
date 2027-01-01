import json
import random
import shutil
import subprocess
import re
import time
from pathlib import Path

import pytest
from starlette.testclient import TestClient

from checker.appeal import affected
from web import content, server

ROOT = Path(__file__).parent.parent
TEXT = {"hindi": "वह घर गया।", "english": "He went home.", "appeal": ""}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(server, "uses_ai", lambda: True)
    for name in ("per_visitor", "per_visitor_basic", "per_day", "messages", "bad_codes"):
        monkeypatch.setattr(server, name, server.Limit(3, 3600))
    monkeypatch.setattr(server, "jobs", {})
    with TestClient(server.application) as c:
        yield c


def finish(client, key):
    for _ in range(100):
        r = client.get(f"/api/check/{key}").json()
        if r["state"] in ("done", "failed"):
            return r
        time.sleep(.02)
    raise AssertionError("check never finished")


def test_every_page_loads_and_unknown_pages_are_404(client):
    pages = ["/", "/about", "/services", "/case-studies", "/blogs", "/credits", "/contact", "/app"]
    pages += [f"/services/{x['slug']}" for x in content.SERVICES] + [f"/case-studies/{x['slug']}" for x in content.CASES]
    pages += [f"/blogs/{x['slug']}" for x in content.POSTS]
    assert all(client.get(p).status_code == 200 for p in pages)
    assert "page is missing" in client.get("/blogs/nope").text and client.get("/blogs/nope").status_code == 404


def test_check_returns_result(client, monkeypatch):
    monkeypatch.setattr(server, "analyse", lambda *t, ai: {"got": list(t)})
    r = client.post("/api/check", json=TEXT)
    assert r.status_code == 202
    assert finish(client, r.json()["id"])["result"]["got"] == [TEXT["hindi"], TEXT["english"], ""]


def test_failed_check_is_reported_without_leaking_text(client, monkeypatch, caplog):
    def boom(*_, **__):
        raise RuntimeError("SECRET TEXT")
    monkeypatch.setattr(server, "analyse", boom)
    r = finish(client, client.post("/api/check", json=TEXT).json()["id"])
    assert r["state"] == "failed" and "result" not in r
    assert "SECRET" not in r["error"] + caplog.text


def test_bad_requests_and_limits(client, monkeypatch):
    monkeypatch.setattr(server, "analyse", lambda *t: {})
    assert client.post("/api/check", content=b"[1]").status_code == 400
    assert client.post("/api/check", json={**TEXT, "english": " "}).status_code == 400
    assert client.post("/api/check", json={**TEXT, "hindi": "क" * (server.MAX_CHARS + 1)}).status_code == 400
    assert client.post("/api/check", content=b"x" * (server.MAX_CHARS * 12 + 3000)).status_code == 400
    assert [client.post("/api/check", json=TEXT).status_code for _ in range(4)] == [202, 202, 202, 429]


def test_access_code(client, monkeypatch):
    monkeypatch.setattr(server, "analyse", lambda *t: {})
    monkeypatch.setattr(server, "ACCESS_CODE", "open")
    assert client.post("/api/check", json={**TEXT, "code": "नहीं"}).status_code == 403
    assert client.post("/api/check", json={**TEXT, "code": "open"}).status_code == 202


def test_contact_is_saved(client, monkeypatch, tmp_path):
    monkeypatch.setattr(server, "DATA", tmp_path)
    assert client.post("/api/contact", json={"message": ""}).status_code == 400
    assert client.post("/api/contact", json={"message": "नमस्ते", "extra": "x"}).status_code == 200
    row = json.loads((tmp_path / "messages.jsonl").read_text(encoding="utf8"))
    assert row["message"] == "नमस्ते" and "extra" not in row


@pytest.mark.skipif(not shutil.which("node"), reason="needs Node")
def test_irys_blackboard_agrees_with_python(tmp_path):
    """The browser uses Irys's logic; Python computes the same answer independently."""
    rng, trials = random.Random(7), [(content.SAMPLE, r) for r in ([], [0], [1], [1, 2], [0, 1, 2, 3, 4])]
    for _ in range(200):
        errors, paras = rng.randint(1, 6), rng.randint(1, 12)
        links = [{"kind": "relies", "paragraph": p, "source": e, "why": ""} for p in range(paras) for e in range(errors) if rng.random() < .15]
        links += [{"kind": "builds", "paragraph": p, "source": q, "why": ""} for p in range(paras) for q in range(p) if rng.random() < .2]
        rng.shuffle(links)
        result = {"findings": [{"hi_ids": [0], "en_ids": [0], "why": "w", "en_quote": ""}] * errors, "appeal": ["x"] * paras, "links": links}
        trials.append((result, [e for e in range(errors) if rng.random() < .4]))
    (tmp_path / "trials.json").write_text(json.dumps(trials), encoding="utf8")
    (tmp_path / "run.mjs").write_text(
        "import fs from 'fs'; const { trace } = await import(process.argv[2]);"
        "const t = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));"
        "console.log(JSON.stringify(t.map(([r, x]) => trace(r, new Set(x)).paragraphs.map(p => p.level))));", encoding="utf8")
    # Node needs module files to end in .mjs unless a package.json says otherwise
    for name in ("blackboard.js", "irys-blackboard.js"):
        shutil.copy(ROOT / "web/static" / name, tmp_path)
    (tmp_path / "package.json").write_text('{"type":"module"}')
    out = subprocess.run(["node", "run.mjs", "./blackboard.js", "trials.json"], cwd=tmp_path, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    for (result, rejected), levels in zip(trials, json.loads(out.stdout), strict=True):
        hit = affected(result["links"], set(rejected))
        assert levels == [min(hit[p]["level"], 2) if p in hit else 0 for p in range(len(result["appeal"]))]


def test_without_ai_the_check_runs_on_this_server_only(client, monkeypatch):
    monkeypatch.setattr(server, "uses_ai", lambda: False)
    monkeypatch.setattr("checker.model.ask", lambda *a, **k: pytest.fail("the model was called"), raising=False)
    text = {"hindi": "दिनांक 15.03.2019 को घटना हुई।\nगवाह ने अभियुक्त को नहीं देखा।\nवह घर चला गया।",
            "english": "The incident took place on 17.03.2019.\nThe witness saw the accused.\nHe went home.",
            "appeal": "1. The incident was on 17.03.2019, two days later.\n2. For the reason in paragraph 1, the delay is fatal.\n3. Bail is sought."}
    r = finish(client, client.post("/api/check", json=text).json()["id"])["result"]
    assert [(f["type"], f["hi_words"], f["en_words"]) for f in r["findings"]] == [("number", "15.03.2019", "17.03.2019"), ("negation", "नहीं", "")]
    assert [(x["kind"], x["paragraph"], x["source"]) for x in r["links"]] == [("relies", 0, 0), ("builds", 1, 0)]
    assert r["ai"] is False and len(r["pairs"]) == 3
    about = client.get("/about").text
    assert "only to this server" in about and "Claude" not in about


def test_public_export_is_sample_only(tmp_path, monkeypatch):
    monkeypatch.setattr(content, "REPO", "https://github.com/example/moolpath")
    from web.export import PAGES, export
    export(tmp_path / "dist")
    pages = {p: (tmp_path / "dist" / p.strip("/") / "index.html").read_text(encoding="utf8") for p in PAGES}
    assert not any("<form" in html for html in pages.values())
    assert "Run Moolpath on your own computer" in pages["/app"] and "never receives them" in pages["/about"]
    assert json.loads((tmp_path / "dist/sample.json").read_text(encoding="utf8"))["pairs"]
    for html in pages.values():  # every local link and file exists
        for url in re.findall(r'(?:href|src)="(/[^"?#]*)', html):
            target = tmp_path / "dist" / url.strip("/")
            assert target.is_file() or (target / "index.html").is_file(), url
