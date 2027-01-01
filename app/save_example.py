"""Rebuild app/example/result.json from the example texts: python -m app.save_example"""
import json
from pathlib import Path

from app.analyse import analyse

HERE = Path(__file__).parent / "example"

if __name__ == "__main__":
    texts = [(HERE / f).read_text(encoding="utf8")
             for f in ("original_hi.txt", "translation_en.txt", "appeal_en.txt")]
    result = analyse(*texts)
    (HERE / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf8")
    for n, f in enumerate(result["findings"]):
        print(n, f["type"], f["hi_ids"], f["en_ids"], "|", f["hi_words"][:60], "|", f["en_words"][:70], "|", f["why"])
    for x in result["links"]:
        print(x["kind"], "para", x["paragraph"] + 1, "<-", x["source"] + (x["kind"] == "builds"), "|", x["why"])
