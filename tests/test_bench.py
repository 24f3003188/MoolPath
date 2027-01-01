import random
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bench.build import plant
from bench.score import locate, score

RNG = lambda: random.Random(0)

DOC = {
    "doc": "d1",
    "hi": ["अपील तीस दिन के भीतर की जाएगी", "राज्य सरकार नियम बना सकेगी", "कोई न्यायालय संज्ञान नहीं करेगा"],
    "en": [{"passage": 0, "text": "The appeal shall be filed within sixty days"},
           {"passage": 1, "text": "The State Government may make rules"}],
    "errors": [{"passage": 0, "type": "number"}, {"passage": 2, "type": "omission"}],
}


def test_negation_flips_both_ways():
    assert plant("negation", "He shall not appeal", RNG()) == "He shall appeal"
    assert plant("negation", "He shall appeal", RNG()) == "He shall not appeal"


def test_number_never_touches_clause_marker():
    assert plant("number", "(3) Nothing here changes", RNG()) is None
    out = plant("number", "(3) within thirty days", RNG())
    assert out == "(3) within sixty days"


def test_number_digit_always_changes():
    for seed in range(50):
        assert plant("number", "under section 18", random.Random(seed)) != "under section 18"


def test_force_and_name():
    assert plant("force", "It shall apply", RNG()) == "It may apply"
    assert plant("name", "The Central Government", RNG()) == "The State Government"


def test_short_headings_are_not_omitted():
    assert plant("omission", "7. Registrars.", RNG()) is None


def test_locate_by_either_language():
    assert locate({"type": "number", "en_quote": "within sixty days"}, DOC) == 0
    assert locate({"type": "omission", "hi_quote": "संज्ञान नहीं करेगा"}, DOC) == 2
    assert locate({"type": "name", "en_quote": "unrelated words entirely"}, DOC) is None


def test_score_counts_hits_and_false_alarms():
    r = score([DOC], {"d1": [
        {"type": "number", "en_quote": "within sixty days"},
        {"type": "force", "en_quote": "may make rules"},
        {"type": "name", "en_quote": "State Government may make"},
    ]})
    assert (r["caught"], r["planted"], r["false_alarms"]) == (1, 2, 1)


def test_failed_document_is_not_scored_as_clean():
    with pytest.raises(KeyError):
        score([DOC], {})
