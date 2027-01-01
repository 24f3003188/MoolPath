"""Build the planted-error test set from MILPaC Acts (Hindi original, English translation).

Writes data/bench/{dev,test}.json. The output contains MILPaC text (CC BY-NC-SA 4.0),
so it stays in the git-ignored data/ folder.

Each document is a run of consecutive passages from one Act. Errors are planted in the
English side only. Laws are split between dev and test, so no law appears in both.
"""
import json
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPLITS = {
    "dev": ["1976_19", "2008_34"],
    "test": ["2006_4", "2007_56", "1969_18"],
}
TYPES = ["omission", "negation", "number", "name", "force"]
DOC_LEN = 12
CLEAN_EVERY = 3  # every third document has no planted error
SEED = 20270101

NUMBER_SWAP = {
    "two": "three", "three": "five", "four": "six", "five": "seven", "six": "nine",
    "seven": "five", "eight": "six", "ten": "twelve", "twelve": "ten", "fifteen": "twenty",
    "thirty": "sixty", "sixty": "thirty", "ninety": "sixty",
    "hundred": "thousand", "thousand": "hundred",
}
NAME_SWAP = [
    ("Central Government", "State Government"),
    ("State Government", "Central Government"),
    ("Chief Registrar", "District Registrar"),
    ("District Registrar", "Chief Registrar"),
    ("State Commission", "National Commission"),
    ("Special Court", "High Court"),
    ("High Court", "District Court"),
    ("Supreme Court", "High Court"),
    ("Appellate Tribunal", "Maintenance Tribunal"),
    ("District Magistrate", "Sub-Divisional Officer"),
    ("Chairperson", "Secretary"),
    ("Registrar", "Magistrate"),
    ("Tribunal", "Commission"),
    ("Commission", "Tribunal"),
]


def _sub_once(text, pattern, repl, rng):
    hits = list(re.finditer(pattern, text))
    if not hits:
        return None
    m = rng.choice(hits)
    new = repl(m) if callable(repl) else repl
    return text[: m.start()] + new + text[m.end():]


def _body_start(text):
    """Skip a leading clause marker such as '(3)', '12.' or '(a)'."""
    m = re.match(r"\s*(\(?\w{1,4}[.)]\s*)+", text)
    return m.end() if m else 0


def plant(kind, text, rng):
    """Return the altered text ('' for an omission), or None if it does not apply."""
    if kind == "omission":
        return "" if len(text.split()) >= 8 else None
    if kind == "negation":
        out = _sub_once(text, r"\b(shall|may|is|are|does|has) not\b", lambda m: m[1], rng)
        return out or _sub_once(text, r"\bshall\b(?! not)", "shall not", rng)
    if kind == "number":
        start = _body_start(text)
        head, body = text[:start], text[start:]
        words = "|".join(NUMBER_SWAP)

        def change(m):
            token = m[0]
            if token.isdigit():
                # change the last digit, always to a different one
                return token[:-1] + str((int(token[-1]) + rng.randint(2, 7)) % 10)
            return NUMBER_SWAP[token]

        out = _sub_once(body, rf"\b(?:{words}|\d{{1,4}})\b", change, rng)
        return head + out if out else None
    if kind == "name":
        for old, new in NAME_SWAP:
            if old in text:
                return text.replace(old, new, 1)
        return None
    if kind == "force":
        options = []
        if re.search(r"\bshall\b(?! not)", text):
            options.append((r"\bshall\b(?! not)", "may"))
        if re.search(r"\bmay\b(?! not)(?! be,)", text):
            options.append((r"\bmay\b(?! not)(?! be,)", "shall"))
        return _sub_once(text, *rng.choice(options), rng) if options else None
    raise ValueError(kind)


def load_acts(path):
    import openpyxl

    rows = openpyxl.load_workbook(path, read_only=True).active.iter_rows(values_only=True)
    acts = {}
    for _, pid, src_lang, src, tgt_lang, tgt in rows:
        if src_lang == "EN" and tgt_lang == "HI" and src and tgt:
            act = "_".join(pid.split("_")[:2])
            clean = [re.sub(r"\s+", " ", s).strip() for s in (tgt, src)]
            acts.setdefault(act, []).append({"id": pid, "hi": clean[0], "en": clean[1]})
    return acts


def build_split(acts, names, rng):
    docs = []
    for act in names:
        segs = acts[act]
        for i in range(0, len(segs) - DOC_LEN + 1, DOC_LEN):
            docs.append({"doc": f"{act}-{i // DOC_LEN:02d}", "pairs": segs[i:i + DOC_LEN]})
    counts = dict.fromkeys(TYPES, 0)
    for n, doc in enumerate(docs):
        doc["errors"] = []
        english = [p["en"] for p in doc["pairs"]]
        want = 0 if n % CLEAN_EVERY == 0 else 2
        used = set()
        # fill the rarest error type first so the types stay balanced
        for kind in sorted(TYPES, key=lambda k: (counts[k], rng.random())):
            if len(doc["errors"]) == want:
                break
            for k in rng.sample(range(DOC_LEN), DOC_LEN):
                if k in used:
                    continue
                new = plant(kind, english[k], rng)
                if new is not None and new != english[k]:
                    doc["errors"].append(
                        {"passage": k, "type": kind, "before": english[k], "after": new})
                    english[k] = new
                    used.add(k)
                    counts[kind] += 1
                    break
        doc["hi"] = [p["hi"] for p in doc["pairs"]]
        # passage index -> text; omitted passages are absent, as in a real document
        doc["en"] = [{"passage": k, "text": t} for k, t in enumerate(english) if t]
        del doc["pairs"]
    return docs, counts


def main():
    acts = load_acts(ROOT / "data/milpac/Acts.xlsx")
    out = ROOT / "data/bench"
    out.mkdir(parents=True, exist_ok=True)
    for n, (split, names) in enumerate(SPLITS.items()):
        docs, counts = build_split(acts, names, random.Random(SEED + n))
        (out / f"{split}.json").write_text(
            json.dumps(docs, ensure_ascii=False, indent=1), encoding="utf-8")
        clean = sum(not d["errors"] for d in docs)
        print(f"{split}: {len(docs)} documents ({clean} clean), errors {counts}")


if __name__ == "__main__":
    main()
