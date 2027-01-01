"""Run the whole analysis on three plain texts. Used by the web app and the saved example."""
import re

from checker import basic
from checker.align import align
from checker.appeal import link
from checker.check import check

MAX_CHARS = 200_000


class BadInput(ValueError):
    pass


def paragraphs(text):
    """Split on blank lines if there are any, otherwise on single lines."""
    text = text.replace("\r\n", "\n").strip()
    parts = re.split(r"\n\s*\n", text) if re.search(r"\n\s*\n", text) else text.split("\n")
    return [re.sub(r"\s+", " ", p).strip() for p in parts if p.strip()]


def analyse(hindi, english, appeal="", model="sonnet", ai=True):
    """With ai=False nothing leaves this machine and only the code checks run."""
    for label, text in (("Hindi original", hindi), ("English translation", english)):
        if not text.strip():
            raise BadInput(f"The {label} is empty.")
    if max(len(hindi), len(english), len(appeal)) > MAX_CHARS:
        raise BadInput(f"Each document must be under {MAX_CHARS:,} characters.")
    letters = re.findall(r"[^\W\d_]", hindi)
    if sum("\u0900" <= c <= "\u097f" for c in letters) < len(letters) / 2:
        raise BadInput("The Hindi original is not readable Devanagari text. Old PDF fonts often "
                       "copy out as garbled letters; paste Unicode text instead.")
    hi, en, ap = paragraphs(hindi), paragraphs(english), paragraphs(appeal)
    findings = check(hi, en, model) if ai else basic.find(hi, en)
    return {"hindi": hi, "english": en, "appeal": ap, "findings": findings,
            "pairs": align(hi, en), "ai": ai,
            "links": link(findings, ap, model) if ai else basic.link(findings, ap)}
