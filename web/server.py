"""Moolpath website and checker. Run locally with: python -m web"""
import asyncio
import hashlib
import json
import logging
import os
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from pathlib import Path

from starlette.applications import Starlette
from starlette.exceptions import HTTPException
from starlette.responses import JSONResponse
from starlette.routing import Mount, Route
from starlette.staticfiles import StaticFiles
from starlette.templating import Jinja2Templates

from app.analyse import BadInput, analyse
from checker import model
from web import content

HERE = Path(__file__).parent
DATA = Path(os.environ.get("MOOLPATH_DATA", HERE.parent / "data"))
ACCESS_CODE = os.environ.get("MOOLPATH_ACCESS_CODE", "")
MAX_CHARS = int(os.environ.get("MOOLPATH_MAX_CHARS", 30_000))
CHECKS_PER_HOUR = int(os.environ.get("MOOLPATH_CHECKS_PER_HOUR", 5))
CHECKS_PER_DAY = int(os.environ.get("MOOLPATH_CHECKS_PER_DAY", 40))
AT_ONCE, WAITING, KEEP = 2, 6, 3600
SAMPLE_ONLY = False  # web.export turns this on for the public site
VERSION = hashlib.sha256(b"".join(f.read_bytes() for f in sorted((HERE / "static").glob("*.*s")))).hexdigest()[:10]
log = logging.getLogger("moolpath")
templates = Jinja2Templates(HERE / "templates")
templates.env.trim_blocks = templates.env.lstrip_blocks = True
templates.env.globals.update(c=content, mode=lambda: mode(), asset_version=VERSION)


class Limit:
    """Sliding-window counter. Kept in memory, so the server must run as one process."""

    def __init__(self, count, seconds):
        self.count, self.seconds, self.hits = count, seconds, defaultdict(deque)

    def allow(self, key):
        now = time.monotonic()
        for k in [k for k, q in self.hits.items() if now - q[-1] > self.seconds]:
            del self.hits[k]
        q = self.hits[key]
        while q and now - q[0] > self.seconds:
            q.popleft()
        if len(q) >= self.count:
            return False
        q.append(now)
        return True


jobs, tasks = {}, set()
per_visitor_basic = Limit(60, 3600)  # checks that use no AI
per_visitor, per_day = Limit(CHECKS_PER_HOUR, 3600), Limit(CHECKS_PER_DAY, 86400)
messages, bad_codes = Limit(5, 3600), Limit(10, 3600)
slots = asyncio.Semaphore(AT_ONCE)


def uses_ai():
    """Set MOOLPATH_AI=off to keep every document on this server."""
    return os.environ.get("MOOLPATH_AI", "auto") != "off" and model.ready()


def mode():
    """What the pages describe: the sample-only public site, or a full copy with or without AI."""
    return "sample" if SAMPLE_ONLY else "ai" if uses_ai() else "basic"


def error(message, status=400):
    return JSONResponse({"error": message}, status)


async def body(request, limit):
    """Read a JSON object of strings without accepting more than `limit` bytes."""
    data = b""
    async for chunk in request.stream():
        data += chunk
        if len(data) > limit:
            raise BadInput("That is too much text for one request.")
    try:
        fields = json.loads(data)
    except ValueError:
        fields = None
    if not isinstance(fields, dict) or not all(isinstance(v, str) for v in fields.values()):
        raise BadInput("The request could not be read.")
    return fields


async def work(key, texts):
    job = jobs[key]
    async with slots:
        job["state"] = "running"
        try:
            job["result"] = await asyncio.to_thread(analyse, *texts, ai=uses_ai())
            job["state"] = "done"
        except BadInput as e:
            job.update(state="failed", error=str(e))
        except Exception as e:  # log the kind only: messages can contain the visitor's text
            log.error("check failed: %s", type(e).__name__)
            job.update(state="failed", error="The check could not be completed, so there is no "
                       "result to show. Please try again in a few minutes.")
        asyncio.get_running_loop().call_later(KEEP, jobs.pop, key, None)


async def start_check(request):
    visitor = request.client.host if request.client else "?"
    try:
        f = await body(request, MAX_CHARS * 12 + 2000)
        texts = [f.get(k, "") for k in ("hindi", "english", "appeal")]
        if ACCESS_CODE and not secrets.compare_digest(f.get("code", "").encode(), ACCESS_CODE.encode()):
            if not bad_codes.allow(visitor):
                return error("Too many wrong codes. Please try again later.", 429)
            return error("That access code is not right.", 403)
        if max(map(len, texts)) > MAX_CHARS:
            raise BadInput(f"Each document must be under {MAX_CHARS:,} characters here.")
        if not texts[0].strip() or not texts[1].strip():
            raise BadInput("Add both the Hindi original and the English translation.")
    except BadInput as e:
        return error(str(e))
    if sum(j["state"] in ("waiting", "running") for j in jobs.values()) >= AT_ONCE + WAITING:
        return error("The checker is busy. Please try again in a few minutes.", 503)
    if not uses_ai():
        if not per_visitor_basic.allow(visitor):
            return error("Too many checks from here. Please try again later.", 429)
    elif not per_visitor.allow(visitor):
        return error(f"You can run {CHECKS_PER_HOUR} checks an hour. Please try again later.", 429)
    elif not per_day.allow("all"):
        return error("Today's limit for live checks has been reached. The sample case still works.", 429)
    key = secrets.token_urlsafe(16)
    jobs[key] = {"state": "waiting"}
    task = asyncio.create_task(work(key, texts))
    tasks.add(task)
    task.add_done_callback(tasks.discard)
    return JSONResponse({"id": key}, 202)


async def check_status(request):
    job = jobs.get(request.path_params["key"])
    if not job:
        return error("That check has expired or does not exist.", 404)
    return JSONResponse({k: job[k] for k in ("state", "result", "error") if k in job})


async def contact(request):
    try:
        f = await body(request, 30_000)
    except BadInput as e:
        return error(str(e))
    row = {k: f.get(k, "").strip()[:4000] for k in ("name", "email", "role", "court", "topic", "message")}
    if not row["message"]:
        return error("Please write a message first.")
    if not messages.allow(request.client.host if request.client else "?"):
        return error("Too many messages from here. Please try again later.", 429)
    DATA.mkdir(parents=True, exist_ok=True)
    with open(DATA / "messages.jsonl", "a", encoding="utf8") as out:
        out.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S%z"), **row}, ensure_ascii=False) + "\n")
    return JSONResponse({"ok": True})


def page(name, **extra):
    async def view(request):
        return templates.TemplateResponse(request, name + ".html", extra)
    return view


def detail(name, items):
    async def view(request):
        slug = request.path_params["slug"]
        item = next((x for x in items if x["slug"] == slug), None)
        if not item:
            raise HTTPException(404)
        i = items.index(item)
        others = [items[(i + n) % len(items)] for n in range(1, 4)]
        return templates.TemplateResponse(request, name + ".html", {"item": item, "others": others})
    return view


async def app_page(request):
    return templates.TemplateResponse(request, "app.html", {
        "needs_code": bool(ACCESS_CODE), "max_chars": MAX_CHARS})


async def missing(request, exc):
    if request.url.path.startswith("/api/"):
        return error("Not found.", 404)
    return templates.TemplateResponse(request, "404.html", status_code=404)


@asynccontextmanager
async def lifespan(_):
    yield
    for t in tasks:
        t.cancel()


class Headers:
    """Security headers, and long caching only for versioned static files."""
    POLICY = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
              "frame-ancestors 'none'; base-uri 'none'; form-action 'self'")

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        static = scope["path"].startswith("/static/")
        cache = b"public, max-age=604800" if static and scope["query_string"] else b"no-cache"

        async def add(message):
            if message["type"] == "http.response.start":
                message["headers"] = [*message["headers"], (b"cache-control", cache),
                                      (b"content-security-policy", self.POLICY.encode()),
                                      (b"x-content-type-options", b"nosniff"),
                                      (b"referrer-policy", b"strict-origin-when-cross-origin")]
            await send(message)
        await self.app(scope, receive, add)


site = Starlette(routes=[
    Route("/", page("home")), Route("/about", page("about")),
    Route("/services", page("services")), Route("/services/{slug}", detail("service", content.SERVICES)),
    Route("/case-studies", page("cases")), Route("/case-studies/{slug}", detail("case", content.CASES)),
    Route("/blogs", page("blogs")), Route("/blogs/{slug}", detail("blog", content.POSTS)),
    Route("/credits", page("credits")), Route("/contact", page("contact")),
    Route("/app", app_page),
    Route("/sample.json", lambda r: JSONResponse(content.SAMPLE)),
    Route("/api/check", start_check, methods=["POST"]), Route("/api/check/{key}", check_status),
    Route("/api/contact", contact, methods=["POST"]),
    Mount("/static", StaticFiles(directory=HERE / "static")),
], exception_handlers={404: missing}, lifespan=lifespan)
application = Headers(site)
