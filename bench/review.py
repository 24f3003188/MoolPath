"""Make a blind review page for unplanted findings on the long held-back documents.

A bilingual reader marks each as a real difference or not, without seeing which method
raised it. The key linking items to methods is saved separately.
"""
import html
import json
import random

from bench.build import ROOT
from bench.run import join_by_act

RUNS = {"plain": (1, 2, 3), "checker": (1, 2)}


def main():
    docs = {d["doc"]: d for d in join_by_act(
        json.loads((ROOT / "data/bench/test.json").read_text(encoding="utf-8")))}
    raised = {}
    for method, trials in RUNS.items():
        for t in trials:
            path = ROOT / f"data/results/test-{method}-sonnet-t{t}-long.json"
            for f in json.loads(path.read_text(encoding="utf-8"))["result"]["false_alarm_list"]:
                raised.setdefault(f"{f['doc']}:{f['passage']}", set()).add(f"{method}-t{t}")
    ids = sorted(raised)
    random.Random(7).shuffle(ids)
    cards = []
    for n, pid in enumerate(ids, 1):
        act, k = pid.split(":")
        if not k.isdigit():
            raise ValueError(f"finding could not be placed: {pid}")
        en = next(p["text"] for p in docs[act]["en"] if p["passage"] == int(k))
        buttons = "".join(f'<label><input type="radio" name="q{n}" value="{v}"> {t}</label>'
                          for v, t in (("real", "Meaning differs"), ("same", "Same meaning"),
                                       ("unsure", "Unsure")))
        cards.append(f'<section><h2>{n}</h2><p lang="hi">{html.escape(docs[act]["hi"][int(k)])}'
                     f'</p><p>{html.escape(en)}</p>{buttons}</section>')
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>Translation review</title>
<style>body{{font:17px/1.6 system-ui;max-width:760px;margin:2rem auto;padding:0 1rem}}
section{{border-top:1px solid #bbb;padding:1rem 0}}h2{{font-size:1rem}}label{{margin-right:1.2rem}}
textarea{{width:100%;height:5rem}}</style>
<h1>Does the English mean the same as the Hindi?</h1>
<p>Compare numbers, names, negatives, missing words, and "shall" against "may". Judge only the
text shown. When you finish, copy the line at the bottom into the chat.</p>
{''.join(cards)}<h2>Your answers</h2><textarea id="out" readonly></textarea>
<script>document.addEventListener('change',()=>{{out.value=Array.from({{length:{len(ids)}}},(_,i)=>{{
const c=document.querySelector(`input[name=q${{i+1}}]:checked`);return (i+1)+':'+(c?c.value:'-')}}).join(' ')}})
</script></html>"""
    out = ROOT / "data/review"
    out.mkdir(parents=True, exist_ok=True)
    (out / "review.html").write_text(page, encoding="utf-8")
    (out / "key.json").write_text(json.dumps(
        [{"item": n, "passage": p, "raised_by": sorted(raised[p])} for n, p in enumerate(ids, 1)],
        indent=1), encoding="utf-8")
    print(len(ids), "items")


if __name__ == "__main__":
    main()
