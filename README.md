# Moolpath

Moolpath compares a Hindi court record with its English translation, flags likely errors, and shows which paragraphs
of an appeal rely on each one. Accept or reject each finding and it writes a correction note you can send.

It is not legal advice. Someone who reads both languages should confirm every finding.

## Run it

You need Python 3.11 or newer.

Windows PowerShell:

    py -m venv .venv; .venv\Scripts\pip install -r requirements.txt
    .venv\Scripts\python -X utf8 -m web

Mac or Linux:

    python3 -m venv .venv; .venv/bin/pip install -r requirements.txt
    .venv/bin/python -X utf8 -m web

Open http://localhost:8420/app. It takes typed text, one paragraph per line, and does not read scans.

## Basic and full check

| | Basic | Full |
|---|---|---|
| Missing passages, changed numbers, lost negatives, may and shall | Simple rules | AI model |
| Names and meaning | No | Yes |
| Appeal links | Repeated numbers and "paragraph 3" references, plus any you add | Found by the model, plus any you add |
| Where your text goes | Stays on your computer | Sent to the model you choose |

The full check uses the first of these it finds:

1. `AI_BASE_URL` and `AI_MODEL`, plus `AI_API_KEY` if needed, for any OpenAI-compatible service. For Ollama the
   address is `http://localhost:11434/v1`.
2. `ANTHROPIC_API_KEY`, for Claude.
3. The `claude` command, if it is installed and signed in.

Set `MOOLPATH_AI=off` to force the basic check. Accuracy has only been tested with Claude, on planted errors in
the text of Indian laws. No lawyer has reviewed the results.

## How it uses Irys

`web/irys` holds the Blackboard event logic from [Irys Stateful Swarms](https://github.com/dl1683/irys-stateful-swarms),
unchanged and under its MIT License. Each flagged passage is recorded as a disputed claim, and the Blackboard reopens
every appeal paragraph that rests on it. `web/static/blackboard.js` is the code that connects the two.

## Public site

The public site only runs the sample case. `python -X utf8 -m web.export` writes it to `dist/`, and Vercel serves that
folder as it is. Run the export again after any change to `web/`. It needs `requirements-dev.txt`.

## Tests

    pip install -r requirements-dev.txt
    python -X utf8 -m pytest

`bench/` holds the planted-error benchmark. It uses [MILPaC](https://github.com/Law-AI/MILPaC), which is for
non-commercial use and is not included here.

## Licence

The code is under the [MIT License](LICENSE). The site design, template graphics, photographs and fonts are not; see
the credits below.

## Credits

The site is based on [Protexy](https://protexy.framer.website/) by RedDevs, and the app layout on
[ClauseCheck](https://clausecheck.framer.ai/). Those designs, the template graphics and the photographs (Unsplash) are
not covered by this project's licence. Fonts are Inter, Inter Tight, Manrope and Noto Sans Devanagari.
