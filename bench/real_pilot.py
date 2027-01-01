"""Pilot on real court sentence pairs (Anuvaad HC/SUVAS, CC BY 4.0). No planted errors.

Runs the checker on a random sample, then has a stronger model judge, blind, every flagged
pair and an equal-sized sample of unflagged pairs.
"""
import json
import random
import re
from concurrent.futures import ThreadPoolExecutor

from bench.build import ROOT
from bench.judge import PROMPT
from checker import model
from checker.check import BATCH, check_batch

TRIAL = re.compile(r"\b(accused|deceased|FIR|prosecution|PW|witness|injur\w+|post.?mortem)\b", re.I)


def main(n=72):
    base = ROOT / "data/anuvaad/suvas/en-hi"
    en, hi = ((base / f"ij-train.{x}").read_text(encoding="utf-8").split("\n") for x in ("en", "hi"))
    pool = sorted({(h.strip(), e.strip()) for h, e in zip(hi, en)
                   if TRIAL.search(e) and 12 <= len(e.split()) <= 90
                   and re.search("[\u0900-\u097f]", h)})
    pairs = random.Random(2027).sample(pool, n)
    hi, en = [p[0] for p in pairs], [p[1] for p in pairs]
    batches = [[((i,), (i,)) for i in range(k, min(k + BATCH, n))] for k in range(0, n, BATCH)]
    with ThreadPoolExecutor(6) as ex:
        found = [f for r in ex.map(lambda b: check_batch(hi, en, b, "sonnet"), batches) for f in r]
    flagged = {}
    for f in found:
        flagged.setdefault(hi.index(f["hi_quote"]), []).append(f)
    quiet = [i for i in range(n) if i not in flagged]
    sample = random.Random(3).sample(quiet, min(len(quiet), len(flagged)))

    def judge(i):
        text = model.ask(PROMPT.format(hi=hi[i], en=en[i]), "opus")
        return json.loads(text[text.rindex("{"):text.rindex("}") + 1])

    todo = list(flagged) + sample
    with ThreadPoolExecutor(12) as ex:
        verdicts = dict(zip(todo, ex.map(judge, todo)))
    agree = sum(verdicts[i]["verdict"] == "differs" for i in flagged)
    missed = sum(verdicts[i]["verdict"] == "differs" for i in sample)
    print(f"{len(pool)} usable pairs; sampled {n}; checker flagged {len(flagged)}")
    print(f"judge agrees on {agree}/{len(flagged)} flagged; finds a difference in "
          f"{missed}/{len(sample)} sampled unflagged")
    for i in todo:
        kinds = [f["type"] for f in flagged.get(i, [])]
        if i in flagged and i in todo[:10] or i in sample and verdicts[i]["verdict"] == "differs":
            print("\n", kinds or "MISSED?", verdicts[i]["verdict"], "|", verdicts[i]["why"][:230])
            for f in flagged.get(i, [])[:2]:
                print("   checker:", f.get("why", "")[:200])
    out = ROOT / "data/results/real-pilot.json"
    out.write_text(json.dumps([{"hi": hi[i], "en": en[i], "flags": flagged.get(i, []),
                                "judge": verdicts.get(i)} for i in range(n)],
                              ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
