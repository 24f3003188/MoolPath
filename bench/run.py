"""Run one method over a split and score it.

  python -m bench.run rules dev
  python -m bench.run plain dev --model sonnet
  python -m bench.run checker dev --model sonnet
"""
import argparse
import json
from concurrent.futures import ThreadPoolExecutor

from bench.build import ROOT
from bench.score import score, show
from checker import check, model
from checker.align import align


def plain(hi, en, name):
    """Baseline: what a person would get by pasting both documents into a chatbot."""
    prompt = (
        "Below is a Hindi legal document and its English translation. Find the errors in the "
        "translation: missing sentences, flipped negatives, wrong numbers or dates, wrong names "
        "or authorities, and changed legal force (such as 'may' for 'shall').\n\n"
        + model.ANSWER_FORMAT + "\n\n=== HINDI ===\n" + "\n".join(hi)
        + "\n\n=== ENGLISH ===\n" + "\n".join(en))
    return model.ask_findings(prompt, name)


def batched(hi, en, name):
    """Stronger baseline: the same plain prompt, on small groups of matched passages."""
    pairs = align(hi, en)
    found = []
    for k in range(0, len(pairs), check.BATCH):
        group = pairs[k:k + check.BATCH]
        found += plain([hi[i] for h, _ in group for i in h],
                       [en[j] for _, e in group for j in e], name)
    return found


def join_by_act(docs):
    """Join a split's short documents into one long document per law."""
    acts = {}
    for d in docs:
        act = acts.setdefault(d["doc"].split("-")[0],
                              {"doc": d["doc"].split("-")[0], "hi": [], "en": [], "errors": []})
        at = len(act["hi"])
        for key in ("en", "errors"):
            act[key] += [{**x, "passage": x["passage"] + at} for x in d[key]]
        act["hi"] += d["hi"]
    return list(acts.values())


METHODS = {
    "rules": lambda hi, en, name: check.rules_only(hi, en),
    "plain": plain,
    "batched": batched,
    "checker": check.check,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("method", choices=METHODS)
    ap.add_argument("split", choices=["dev", "test"])
    ap.add_argument("--model", default="sonnet")
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--trial", type=int, default=1, help="repeat number")
    ap.add_argument("--long", action="store_true", help="one document per law")
    args = ap.parse_args()
    model.CACHE, model.TRIAL = ROOT / "data/cache", args.trial
    docs = json.loads((ROOT / f"data/bench/{args.split}.json").read_text(encoding="utf-8"))
    if args.long:
        docs = join_by_act(docs)

    def one(doc):
        return METHODS[args.method](doc["hi"], [p["text"] for p in doc["en"]], args.model)

    with ThreadPoolExecutor(args.workers) as pool:
        found = dict(zip([d["doc"] for d in docs], pool.map(one, docs)))
    result = score(docs, found)
    label = args.method if args.method == "rules" else f"{args.method}-{args.model}-t{args.trial}"
    if args.long:
        label += "-long"
    out = ROOT / f"data/results/{args.split}-{label}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"result": result, "findings": found}, ensure_ascii=False,
                              indent=1), encoding="utf-8")
    show(f"{args.split} {label}", result)


if __name__ == "__main__":
    main()
