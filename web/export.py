"""Writes the public site, sample case only, to dist/ as plain files: python -X utf8 -m web.export"""
import json
import shutil
from pathlib import Path

from starlette.testclient import TestClient

from web import content, server

ROOT = Path(__file__).parent.parent
OUT = ROOT / "dist"
PAGES = ["/", "/about", "/services", "/case-studies", "/blogs", "/credits", "/contact", "/app"]
PAGES += [f"/{kind}/{x['slug']}" for kind, items in
          (("services", content.SERVICES), ("case-studies", content.CASES), ("blogs", content.POSTS)) for x in items]


def export(out=OUT):
    shutil.rmtree(out, ignore_errors=True)
    before, server.SAMPLE_ONLY = server.SAMPLE_ONLY, True
    try:
        client = TestClient(server.application)
        for url in PAGES:
            r = client.get(url)
            r.raise_for_status()
            target = out / url.strip("/") / "index.html"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(r.content)
        (out / "404.html").write_bytes(client.get("/missing-page").content)
    finally:
        server.SAMPLE_ONLY = before
    (out / "sample.json").write_text(json.dumps(content.SAMPLE, ensure_ascii=False), encoding="utf8")
    shutil.copytree(server.HERE / "static", out / "static")


if __name__ == "__main__":
    if not content.REPO:
        print("Warning: set REPO in web/content.py first, or the GitHub links will not work.")
    export()
    print(f"Wrote {len(PAGES)} pages to {OUT}")
