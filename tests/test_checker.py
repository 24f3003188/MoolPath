import pytest

from checker.align import align
from checker.check import grounded
from checker.model import ModelError, parse_findings
from checker.appeal import affected, valid_links
from checker.check import rules_only
from checker.rules import number_note, numbers

HI = ["(1) अपील तीस दिन के भीतर की जाएगी ।", "(2) राज्य सरकार नियम बना सकेगी ।",
      "(3) कोई न्यायालय धारा 18 के अधीन संज्ञान नहीं करेगा ।"]
EN = ["(1) The appeal shall be filed within thirty days.", "(2) The State Government may make rules.",
      "(3) No court shall take cognizance under section 18."]


def test_align_matches_and_finds_gap():
    assert align(HI, EN) == [((0,), (0,)), ((1,), (1,)), ((2,), (2,))]
    assert align(HI, [EN[0], EN[2]]) == [((0,), (0,)), ((1,), ()), ((2,), (1,))]


def test_numbers_read_words_digits_and_skip_marker():
    assert numbers(HI[0], "hi") == numbers(EN[0], "en") == {30: 1}
    assert numbers("धारा १८", "hi") == {18: 1}


def test_number_mismatch_is_found_and_match_is_not():
    assert number_note(HI[0], EN[0].replace("thirty", "sixty"))
    assert number_note(HI[0], EN[0]) is None


def test_added_and_missing_passages_are_both_reported():
    extra = "(9) The accused had confessed to the police in the presence of two witnesses."
    kinds = [f["type"] for f in rules_only(HI, [EN[0], EN[2], extra])]
    assert kinds == ["omission", "addition"]


def test_split_paragraph_is_not_called_an_omission():
    hi = ["गवाह ने कहा कि वह घर पर था और उसने रात में शोर सुना और वह बाहर आया", HI[1]]
    en = ["The witness said that he was at home", "and he heard a noise at night and came out", EN[1]]
    assert align(hi, en) == [((0,), (0, 1)), ((1,), (2,))]


def test_invented_quotes_are_dropped():
    assert grounded({"hi_quote": "तीस दिन", "en_quote": "thirty days"}, HI[0], EN[0])
    assert not grounded({"hi_quote": "तीस दिन", "en_quote": "ninety days"}, HI[0], EN[0])


def test_bad_reply_raises_instead_of_meaning_no_errors():
    with pytest.raises(ModelError):
        parse_findings("I could not read that.")
    assert parse_findings("```json\n[]\n```") == []


def test_last_array_wins_when_the_model_revises():
    reply = '[{"type": "name"}]\nOn reflection:\n[{"type": "number"}]\nSee section [3].'
    assert parse_findings(reply) == [{"type": "number"}]


APPEAL = ["Intro.", "The report was late.", "So it deserves no weight.", "The witness is hostile.",
          "With the report gone, the conviction fails."]
LINKS = [{"kind": "relies", "paragraph": "P2", "error": "E1", "quote": "was late"},
         {"kind": "builds", "paragraph": 3, "on": 2, "quote": "no weight"},
         {"kind": "builds", "paragraph": 5, "on": 3, "quote": "the report gone"}]


def test_damage_spreads_and_rejecting_the_error_clears_it():
    links = valid_links(LINKS, 1, APPEAL)
    assert {p: r["level"] for p, r in affected(links).items()} == {1: 1, 2: 2, 4: 3}
    assert affected(links, rejected={0}) == {}


def test_bad_links_are_dropped():
    bad = [{**LINKS[0], "quote": "words not in the paragraph"}, {**LINKS[0], "error": 7},
           {**LINKS[1], "on": 4}, {**LINKS[1], "paragraph": 99}, {"kind": "other", "paragraph": 2, "quote": "was late"}]
    assert valid_links(bad, 1, APPEAL) == []


def test_any_openai_compatible_service_can_be_used(monkeypatch):
    import json
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from checker import model
    seen, answer = {}, {"choices": [{"finish_reason": "stop", "message": {"content": "[]"}}]}

    class Service(BaseHTTPRequestHandler):
        def do_POST(self):
            seen.update(path=self.path, auth=self.headers["Authorization"],
                        body=json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(seen.get("status", 200))
            self.end_headers()
            self.wfile.write(json.dumps(answer).encode())

        def log_message(self, *_):
            pass

    with HTTPServer(("127.0.0.1", 0), Service) as s:
        threading.Thread(target=s.serve_forever, daemon=True).start()
        monkeypatch.setenv("AI_BASE_URL", f"http://127.0.0.1:{s.server_port}/v1/")
        monkeypatch.setenv("AI_MODEL", "some-model")
        monkeypatch.setenv("AI_API_KEY", "test-key")
        assert model.ready() and model.ask("hello", "sonnet") == "[]"
        assert seen["path"] == "/v1/chat/completions" and seen["auth"] == "Bearer test-key"
        assert seen["body"]["model"] == "some-model" and seen["body"]["messages"][1]["content"] == "hello"
        answer["choices"][0]["finish_reason"] = "length"
        with pytest.raises(model.ModelError, match="stopped early"):
            model.ask("hello", "sonnet")
        seen["status"] = 401
        with pytest.raises(model.ModelError, match="error 401"):
            model.ask("hello", "sonnet")
        s.shutdown()
