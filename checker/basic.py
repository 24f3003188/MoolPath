"""The checks and appeal links that need no AI model. Used when the server has none."""
import re

from checker.check import _flat, rules_only
from checker.rules import EN, HI, numbers

DATE = r"\d{1,2}[./-]\d{1,2}[./-]\d{2,4}"
REFERENCE = re.compile(r"\bparagraphs?\s+((?:\d+)(?:\s*(?:,|and|to|&)\s*\d+)*)(?!\s*\d)(?!\s+of\b)", re.I)


def _token(text, values, words):
    """The first date or number in the text that carries one of the values."""
    for m in re.finditer(DATE + r"|\d+|[a-z]+|[\u0900-\u097f]+", text, re.I):
        parts = [int(d) for d in re.findall(r"\d+", m[0])] or [words.get(m[0].lower())]
        if any(v in values for v in parts):
            return m[0], text[m.end():m.end() + 30]
    return "", ""


def find(hi, en):
    found = rules_only(hi, en)
    for f in found:
        if f["type"] == "number":
            a, b = numbers(f["hi_quote"], "hi"), numbers(f["en_quote"], "en")
            f["hi_words"] = _token(f["hi_quote"], a - b, HI)[0]
            f["en_words"] = _token(f["en_quote"], b - a, EN)[0]
            f["why"] = (f"The Hindi says {f['hi_words']} and the English says {f['en_words']}."
                        if f["hi_words"] and f["en_words"] else f["why"])
    return sorted(found, key=lambda f: (f["hi_ids"] or f["en_ids"])[0])


def link(findings, appeal):
    """Link a wrong number to appeal paragraphs that repeat it, and follow 'paragraph 3 above'."""
    out = []
    for i, f in enumerate(findings):
        if f["type"] != "number" or not f["en_words"]:
            continue
        word = re.escape(f["en_words"])
        if not re.fullmatch(DATE, f["en_words"]):
            # a bare number matches too much, so the word after it must match as well
            after = re.match(r"\s+([a-z]{3,})", f["en_quote"].split(f["en_words"], 1)[1], re.I)
            if not after:
                continue
            word += r"\s+" + re.escape(after[1])
        for p, text in enumerate(appeal):
            m = re.search(rf"(?<![\w.]){word}(?!\w)", text, re.I)
            if m:
                out.append({"kind": "relies", "paragraph": p, "source": i, "quote": m[0],
                            "why": f"It repeats {m[0]}, which the Hindi does not support."})
    for p, text in enumerate(appeal):
        seen = set()
        for m in REFERENCE.finditer(_flat(text)):
            nums = [int(n) for n in re.findall(r"\d+", m[1])]
            if re.search(r"\bto\b", m[1]) and len(nums) == 2:
                nums = list(range(nums[0], nums[1] + 1))
            for n in nums:
                if 1 <= n <= p and n not in seen:
                    seen.add(n)
                    out.append({"kind": "builds", "paragraph": p, "source": n - 1, "quote": m[0],
                                "why": f"It refers back to paragraph {n}."})
    return out
