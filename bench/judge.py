"""Blind model review of the disputed alarms, with controls that test the judge itself.

Mixes three kinds of passage: disputed alarms, passages no method flagged, and planted
errors. The judge sees one pair per call and is not told which kind it is.
"""
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor

from bench.build import ROOT
from bench.run import join_by_act
from checker import model

PROMPT = """Here is one passage of an Indian law in Hindi and an English text said to be its translation.
Does the English differ from the Hindi in legal meaning? A difference means a number, section
reference, person or authority, negative, obligation versus discretion, or a dropped or added
condition is not the same. Different style, word order, spelling or clause lettering is not a
difference. Many passages are perfectly good translations.

HINDI: {hi}

ENGLISH: {en}

End with one line of JSON: {{"verdict": "differs" or "same", "why": "one short sentence"}}"""


def main(name, trials=2):
    docs = {d["doc"]: d for d in join_by_act(
        json.loads((ROOT / "data/bench/test.json").read_text(encoding="utf-8")))}
    key = json.loads((ROOT / "data/review/key.json").read_text(encoding="utf-8"))
    disputed = [x["passage"] for x in key]
    planted = [f"{a}:{e['passage']}" for a, d in docs.items() for e in d["errors"] if e["after"]]
    everything = [f"{a}:{p['passage']}" for a, d in docs.items() for p in d["en"]
                  if len(p["text"].split()) >= 12]
    rng = random.Random(11)
    quiet = rng.sample(sorted(set(everything) - set(disputed) - set(planted)), 18)
    groups = {"disputed": disputed, "unflagged": quiet, "planted": rng.sample(planted, 12)}
    jobs = [(g, p, t) for g, ps in groups.items() for p in ps for t in range(1, trials + 1)]
    rng.shuffle(jobs)

    def judge(job):
        _, pid, _ = job
        act, k = pid.split(":")
        en = next(p["text"] for p in docs[act]["en"] if p["passage"] == int(k))
        text = model.ask(PROMPT.format(hi=docs[act]["hi"][int(k)], en=en), name)
        reply = json.loads(text[text.rindex("{"):text.rindex("}") + 1])
        if reply["verdict"] not in ("differs", "same"):
            raise ValueError(text[-200:])
        return reply

    with ThreadPoolExecutor(12) as pool:
        replies = list(pool.map(judge, jobs))
    table = {}
    for (g, pid, _), r in zip(jobs, replies):
        table.setdefault((g, pid), []).append(r)
    for g, ps in groups.items():
        both = sum(all(r["verdict"] == "differs" for r in table[g, p]) for p in ps)
        any_ = sum(any(r["verdict"] == "differs" for r in table[g, p]) for p in ps)
        print(f"{g}: differs in every run {both}/{len(ps)}, in at least one {any_}/{len(ps)}")
    raised = {x["passage"]: x["raised_by"] for x in key}
    for g in ("disputed", "unflagged"):
        for p in groups[g]:
            v = [r["verdict"] for r in table[g, p]]
            if g == "disputed" or "differs" in v:
                print(g, p, v, raised.get(p, ""), table[g, p][0]["why"][:170])
    (ROOT / f"data/review/judge-{name}.json").write_text(json.dumps(
        [{"group": g, "passage": p, "replies": r} for (g, p), r in table.items()],
        ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "opus")
