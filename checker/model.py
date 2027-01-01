"""Model calls. The first of these that is set up is used:

1. AI_BASE_URL and AI_MODEL (and AI_API_KEY if needed): any OpenAI-compatible service, hosted or local.
2. ANTHROPIC_API_KEY: the Claude API.
3. The signed-in `claude` command.
"""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import urllib.error
import urllib.request

CACHE = None  # folder for saved replies; set by the benchmark runner
TRIAL = 1     # repeat number, so repeat runs are not served from the cache
TYPES = {"omission", "addition", "negation", "number", "name", "force", "meaning"}
API_MODELS = {"sonnet": "claude-sonnet-5-6", "opus": "claude-opus-5-6"}
SYSTEM = "You check legal translations."
ANSWER_FORMAT = (
    'Reply with only a JSON array. Each item: {"type": "omission|negation|number|name|force", '
    '"hi_quote": "exact words from the Hindi", "en_quote": "exact words from the English, or '
    'empty for an omission", "why": "one short sentence"}. Reply [] if there are no errors.')


class ModelError(RuntimeError):
    pass


class BadReply(ModelError):
    pass


def ready():
    return bool(os.environ.get("AI_BASE_URL") or os.environ.get("ANTHROPIC_API_KEY") or shutil.which("claude"))


def ask(prompt, name):
    if os.environ.get("AI_BASE_URL"):
        return ask_compatible(prompt)
    return ask_api(prompt, name) if os.environ.get("ANTHROPIC_API_KEY") else ask_cli(prompt, name)


def ask_compatible(prompt):
    """Any service with an OpenAI-style /chat/completions address."""
    model, key = os.environ.get("AI_MODEL"), os.environ.get("AI_API_KEY")
    if not model:
        raise ModelError("Set AI_MODEL to the name of the model to use")
    request = urllib.request.Request(
        os.environ["AI_BASE_URL"].rstrip("/") + "/chat/completions",
        json.dumps({"model": model, "messages": [{"role": "system", "content": SYSTEM},
                                                 {"role": "user", "content": prompt}]}).encode(),
        {"Content-Type": "application/json", **({"Authorization": f"Bearer {key}"} if key else {})})
    try:
        with urllib.request.urlopen(request, timeout=500) as r:
            choice = json.load(r)["choices"][0]
    except urllib.error.HTTPError as e:
        raise ModelError(f"The AI service answered with error {e.code}") from None
    except OSError:
        raise ModelError("Could not reach the AI service") from None
    except (ValueError, KeyError, IndexError, TypeError):
        raise ModelError("The AI service sent a reply that could not be read") from None
    if choice.get("finish_reason") not in ("stop", None):
        raise ModelError(f"The model stopped early ({choice['finish_reason']})")
    return choice["message"]["content"] or ""


def ask_api(prompt, name):
    import anthropic

    try:
        with anthropic.Anthropic().beta.messages.stream(
            model=API_MODELS.get(name, name), max_tokens=64000, system=SYSTEM,
            output_config={"effort": "medium"},
            betas=["server-side-fallback-2026-07-01"], fallbacks="default",
            messages=[{"role": "user", "content": prompt}],
        ) as stream:
            reply = stream.get_final_message()
    except anthropic.AuthenticationError:
        raise ModelError("The Claude API key was not accepted") from None
    except anthropic.RateLimitError:
        raise ModelError("The Claude API is rate limited; try again shortly") from None
    except anthropic.APIStatusError as e:
        raise ModelError(f"Claude API error {e.status_code}: {e.message}") from None
    except anthropic.APIConnectionError:
        raise ModelError("Could not reach the Claude API") from None
    if reply.stop_reason != "end_turn":
        raise ModelError(f"The model stopped early ({reply.stop_reason})")
    return "".join(b.text for b in reply.content if b.type == "text")


def ask_cli(prompt, name):
    exe = shutil.which("claude")
    if not exe:
        raise ModelError("Set ANTHROPIC_API_KEY, or install and sign in to the claude command")
    cmd = [exe, "-p", "--model", name, "--tools", "", "--strict-mcp-config",
           "--setting-sources", "", "--disable-slash-commands", "--no-session-persistence",
           "--system-prompt", SYSTEM, "--output-format", "json"]
    run = subprocess.run(cmd, input=prompt, capture_output=True, text=True, encoding="utf-8",
                         timeout=500, cwd=tempfile.gettempdir())
    try:
        reply = json.loads(run.stdout)
    except ValueError:
        raise ModelError((run.stderr or run.stdout)[:300]) from None
    if reply.get("is_error") or run.returncode:
        raise ModelError(str(reply.get("result"))[:300])
    return reply["result"]


def parse_list(text):
    """Return the last JSON array of objects in the reply (models sometimes revise one).

    Raises rather than treating a bad reply as 'no errors'.
    """
    decoder, found, at = json.JSONDecoder(), None, text.find("[")
    while at != -1:
        try:
            value, end = decoder.raw_decode(text, at)
            if isinstance(value, list) and all(isinstance(v, dict) for v in value):
                found = value
        except ValueError:
            end = at + 1
        at = text.find("[", end)
    if found is None:
        raise BadReply("No readable JSON array in reply: " + text[:200])
    return found


def parse_findings(text):
    return [f for f in parse_list(text) if f.get("type") in TYPES]


def ask_findings(prompt, name):
    return ask_list(prompt, name, parse_findings)


def ask_list(prompt, name, parse=parse_list, tries=3):
    """Ask, retrying unreadable replies. Readable replies are saved when CACHE is set."""
    saved = None
    if CACHE:
        key = hashlib.sha256(f"{name}\n{TRIAL}\n{prompt}".encode()).hexdigest()[:24]
        saved = CACHE / f"{key}.txt"
        if saved.exists():
            return parse(saved.read_text(encoding="utf-8"))
    for attempt in range(tries):
        reply = ask(prompt, name)
        try:
            findings = parse(reply)
        except BadReply:
            if attempt == tries - 1:
                raise
            continue
        if saved:
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_text(reply, encoding="utf-8")
        return findings
