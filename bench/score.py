"""Score findings against the planted errors.

A finding is {"type", "hi_quote", "en_quote"}. Every system is scored the same way:
its quotes are mapped back to a passage, and a planted error counts as caught when a
finding points at that passage. Anything else is a false alarm.
"""
import re
from difflib import SequenceMatcher

MIN_MATCH = 0.6


def _norm(s):
    return re.sub(r"[\W_]+", " ", s or "").strip().lower()


def _overlap(quote, text):
    """Share of the quote found, in order, inside the text."""
    q, t = _norm(quote), _norm(text)
    if not q or not t:
        return 0.0
    if f" {q} " in f" {t} ":
        return 1.0
    blocks = SequenceMatcher(None, q, t, autojunk=False).get_matching_blocks()
    return sum(b.size for b in blocks if b.size >= 4) / len(q)


def locate(finding, doc):
    """Return the passage a finding points at, or None."""
    totals = {}
    for k, text in enumerate(doc["hi"]):
        totals[k] = _overlap(finding.get("hi_quote"), text)
    if finding.get("type") != "omission" or not _norm(finding.get("hi_quote")):
        for p in doc["en"]:
            totals[p["passage"]] = totals.get(p["passage"], 0) + _overlap(
                finding.get("en_quote"), p["text"])
    best = max(totals, key=totals.get)
    return best if totals[best] >= MIN_MATCH else None


def score(docs, findings_by_doc):
    """Documents missing from findings_by_doc raise: a failed run is never a clean result."""
    per_type, false_alarms = {}, []
    clean_docs_flagged = typed_right = 0
    for doc in docs:
        findings = findings_by_doc[doc["doc"]]
        planted = {e["passage"]: e["type"] for e in doc["errors"]}
        caught, wrong = {}, {}
        for n, f in enumerate(findings):
            k = locate(f, doc)
            if k in planted:
                caught.setdefault(k, set()).add(f.get("type"))
            else:
                # several findings on one passage are one alarm to a reader
                wrong.setdefault(k if k is not None else f"unplaced-{n}", f)
        for k, kind in planted.items():
            row = per_type.setdefault(kind, [0, 0])
            row[0] += k in caught
            row[1] += 1
            typed_right += kind in caught.get(k, ())
        false_alarms += [{"doc": doc["doc"], "passage": k, **f} for k, f in wrong.items()]
        clean_docs_flagged += bool(not planted and wrong)
    hit = sum(r[0] for r in per_type.values())
    total = sum(r[1] for r in per_type.values())
    precision = hit / (hit + len(false_alarms)) if hit + len(false_alarms) else 0.0
    recall = hit / total if total else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "caught": hit, "planted": total, "recall": recall, "precision": precision, "f1": f1,
        "type_correct": typed_right, "per_type": per_type,
        "false_alarms": len(false_alarms),
        "clean_docs": sum(not d["errors"] for d in docs),
        "clean_docs_flagged": clean_docs_flagged,
        "false_alarm_list": false_alarms,
    }


def show(name, r):
    kinds = "  ".join(f"{k} {a}/{b}" for k, (a, b) in sorted(r["per_type"].items()))
    print(f"{name}: caught {r['caught']}/{r['planted']} (recall {r['recall']:.0%}), "
          f"precision {r['precision']:.0%}, F1 {r['f1']:.2f}, "
          f"false alarms {r['false_alarms']}, "
          f"clean docs flagged {r['clean_docs_flagged']}/{r['clean_docs']}\n   {kinds}")
