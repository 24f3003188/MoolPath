"""Numbers and dates that can be compared without a model."""
import re
from collections import Counter

EN = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
      "nine": 9, "ten": 10, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
      "sixty": 60, "ninety": 90, "hundred": 100, "thousand": 1000, "thousands": 1000,
      "lakh": 100000, "lakhs": 100000}
HI = {"दो": 2, "तीन": 3, "चार": 4, "पांच": 5, "पाँच": 5, "छह": 6, "छः": 6, "छ": 6, "सात": 7,
      "आठ": 8, "नौ": 9, "दस": 10, "बारह": 12, "पंद्रह": 15, "पन्द्रह": 15, "बीस": 20, "तीस": 30,
      "साठ": 60, "नब्बे": 90, "सौ": 100, "हजार": 1000, "हज़ार": 1000, "लाख": 100000}
DIGITS = str.maketrans("०१२३४५६७८९", "0123456789")


def numbers(text, lang):
    """Numbers in the passage, ignoring its leading clause marker."""
    text = text.translate(DIGITS).lower()
    text = re.sub(r"^\s*(\(?[\w\u0900-\u097f]{1,4}[.)]\s*)+", "", text)
    words = EN if lang == "en" else HI
    found = [int(d) for d in re.findall(r"\d+", text)]
    found += [words[w] for w in re.findall(r"[a-z]+|[\u0900-\u097f]+", text) if w in words]
    return Counter(found)


def number_note(hi_text, en_text):
    """Describe a number mismatch, or return None.

    Requires a difference on both sides: one-sided gaps are usually spelling or scan noise.
    """
    a, b = numbers(hi_text, "hi"), numbers(en_text, "en")
    if (a - b) and (b - a):
        return f"Hindi has {sorted(a - b)}, English has {sorted(b - a)}"
    return None


HI_NOT = re.compile(r"(?<![\u0900-\u097f])(नहीं|नही|न|ना|मत|बिना|सिवाय|अन्यथा|इनकार|इंकार)(?![\u0900-\u097f])")
EN_NOT = re.compile(r"\b(not|no|nor|never|neither|none|nothing|without|cannot|unless|except|otherwise|"
                    r"den(?:y|ied|ies)|refus\w+|fail\w*|absence|absent|lack\w*|nobody|n't|un\w{4,}|in(?:valid|applicable|eligible|sufficient))\b|n't\b", re.I)
HI_NOT_PLAIN = re.compile(r"(?<![\u0900-\u097f])(नहीं|नही)(?![\u0900-\u097f])")
EN_NOT_PLAIN = re.compile(r"\b(?:did|does|do|is|was|were|are|has|have|had|shall|may|will|would|could|can|should)\s*(?:not|n't)\b|\bcannot\b", re.I)
HI_MAY = re.compile(r"सक(?:ेगा|ेगी|ेंगे|ेंगी|ता|ती|ते)(?![\u0900-\u097f])")
EN_MAY = re.compile(r"\b(may|can|could|might|able|entitled|competent|power)\b", re.I)
EN_MUST = re.compile(r"\b(shall|must)\b", re.I)


def negative_note(hi_text, en_text):
    """Return (Hindi word, English word, note) when a clear negative is on one side only."""
    h, e = HI_NOT_PLAIN.search(hi_text), EN_NOT_PLAIN.search(en_text)
    if h and not EN_NOT.search(en_text):
        return h[0], "", "The Hindi has a negative and the English does not."
    if e and not HI_NOT.search(hi_text):
        return "", e[0], "The English has a negative and the Hindi does not."
    return None


def force_note(hi_text, en_text):
    """Return (Hindi word, English word, note) when 'may' and 'shall' look swapped."""
    h, may, must = HI_MAY.search(hi_text), EN_MAY.search(en_text), EN_MUST.search(en_text)
    if h and must and not may:
        return h[0], must[0], "The Hindi gives a choice and the English makes it compulsory."
    only_may = re.search(r"\bmay\b", en_text)
    if only_may and not h and not must and re.search(r"(?:ेगा|ेगी|ेंगे|होगा|होगी|होंगे)(?![\u0900-\u097f])", hi_text):
        return "", only_may[0], "The Hindi reads as compulsory and the English says may."
    return None
