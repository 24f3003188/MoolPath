"""Match Hindi passages to English passages, in order, without a model.

Dynamic programming over matches, joins and gaps. An unmatched Hindi passage is a
likely omission from the translation.
"""
import re

from checker.rules import numbers

GAP = 1.1
JOIN = 0.7
# Hindi clause letters and the English letters they are normally rendered as
LETTERS = dict(zip("कखगघङचछजझञटठडढ", "abcdefghijklmn"))


def marker(text):
    m = re.match(r"\s*\(?\s*([0-9]{1,3}|[a-z]|[क-ह]\u093c?)\s*[.)]", text)
    return LETTERS.get(m[1], m[1]) if m else None


def cost(hi, en):
    a, b = len(hi.split()) + 2, len(en.split()) + 2
    c = 1.2 * (1 - min(a, b) / max(a, b))
    mh, me = marker(hi), marker(en)
    if mh and me:
        c += -0.5 if mh == me else 0.9
    elif mh or me:
        c += 0.5
    nh, ne = set(numbers(hi, "hi")), set(numbers(en, "en"))
    if nh or ne:
        c += 0.8 * (1 - len(nh & ne) / len(nh | ne))
    return c


def align(hi, en):
    """Return [(hindi_indexes, english_indexes), ...] in reading order.

    Usually one to one. A side is empty for missing or added text, and two passages can
    match one when a translator split or joined unnumbered paragraphs.
    """
    n, m = len(hi), len(en)
    best = [[float("inf")] * (m + 1) for _ in range(n + 1)]
    step = [[None] * (m + 1) for _ in range(n + 1)]
    best[0][0] = 0.0
    for i in range(n + 1):
        for j in range(m + 1):
            moves = [(1, 1), (1, 0), (0, 1)]
            # a passage with its own number is a separate paragraph, so never join it
            if i > 1 and j and not marker(hi[i - 1]):
                moves.append((2, 1))
            if j > 1 and i and not marker(en[j - 1]):
                moves.append((1, 2))
            for a, b in moves:
                if a > i or b > j:
                    continue
                if a and b:
                    c = cost(" ".join(hi[i - a:i]), " ".join(en[j - b:j])) + JOIN * (a + b - 2)
                else:
                    c = GAP
                if best[i - a][j - b] + c < best[i][j]:
                    best[i][j], step[i][j] = best[i - a][j - b] + c, (a, b)
    pairs, i, j = [], n, m
    while i or j:
        a, b = step[i][j]
        pairs.append((tuple(range(i - a, i)), tuple(range(j - b, j))))
        i, j = i - a, j - b
    return pairs[::-1]
