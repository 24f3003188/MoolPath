import { trace } from "./blackboard.js";

const $ = id => document.getElementById(id), all = q => [...document.querySelectorAll(q)];
const NAMES = { omission: "Left out of the English", addition: "Not in the Hindi", negation: "Negative changed", number: "Number changed", name: "Name changed", force: "Legal force changed", meaning: "Meaning changed" };
const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
let result = null, latest = null, sample = null, own = null, choice = new Map(), picked = 0;

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) if (v !== null && v !== false) k === "class" ? node.className = v : node.setAttribute(k, v === true ? "" : v);
  node.append(...children.flat().filter(c => c !== null && c !== undefined));
  return node;
}

// Where a phrase starts, as whole words if possible, so that 3 does not match inside 13
function find(text, words) {
  const safe = words.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"), m = new RegExp(`(?<![\\p{L}\\p{M}\\p{N}])${safe}(?![\\p{L}\\p{M}\\p{N}])`, "u").exec(text);
  return m ? m.index : text.indexOf(words);
}
// Wraps each quoted phrase in <mark>. Uses text nodes only, never HTML.
function marked(text, quotes) {
  const spans = quotes.filter(q => q.words).map(q => [find(text, q.words), q]).filter(([at]) => at >= 0).sort((a, b) => a[0] - b[0]);
  const out = []; let from = 0;
  for (const [at, q] of spans) { if (at < from) continue; out.push(text.slice(from, at), el("mark", { "data-state": q.state || "open" }, q.words)); from = at + q.words.length; }
  return [...out, text.slice(from)];
}
const plain = text => text.replace(/^\d+[.)]\s*/, "");
const rejected = () => new Set([...choice].filter(([, v]) => v === "rejected").map(([i]) => i));
const words = list => list.length < 2 ? list.join("") : `${list.slice(0, -1).join(", ")} and ${list.at(-1)}`;
const place = f => f.hi_ids.length ? `Record paragraph ${f.hi_ids.map(n => n + 1).join(", ")}` : `English paragraph ${f.en_ids.map(n => n + 1).join(", ")}`;

// Appeal paragraphs that rest on one error alone
function reach(i) {
  const others = new Set(result.findings.map((_, n) => n).filter(n => n !== i));
  return trace(result, others).paragraphs.map((x, p) => ({ ...x, p })).filter(x => x.level);
}

function flag(f, i) {
  const state = choice.get(i), hit = reach(i).map(x => x.p), { appeal } = result;
  const act = (to, label) => el("button", { type: "button", "data-choose": to, "data-i": i, "aria-pressed": String(state === to) }, label);
  return el("div", { class: "flag", id: `e${i}`, "data-i": i, "data-state": state || "open", "aria-current": i === picked ? "true" : null },
    el("p", { class: "flag-title" }, el("b", {}, `Error ${i + 1}`), ` ${NAMES[f.type] || f.type}`),
    el("p", {}, f.why),
    appeal.length ? el("p", { class: "hits" }, hit.length ? [state === "rejected" ? "Would affect appeal paragraph " : "Affects appeal paragraph ", ...hit.flatMap((p, n) => [n ? " " : null, el("button", { type: "button", "data-para": p }, String(p + 1))])] : "No appeal paragraph relies on it") : null,
    el("div", { class: "acts", role: "group", "aria-label": `Decision on error ${i + 1}` }, act("accepted", "Accept"), act("rejected", "Reject"),
      appeal.length ? el("select", { "data-link": i, "aria-label": `Link error ${i + 1} to an appeal paragraph` }, el("option", { value: "" }, "Link a paragraph"),
        ...appeal.map((_, p) => p).filter(p => !result.links.some(x => x.kind === "relies" && x.source === i && x.paragraph === p)).map(p => el("option", { value: p }, `Paragraph ${p + 1}`))) : null));
}

function drawRecord() {
  const { findings, pairs, hindi, english } = result, home = findings.map(f => Math.max(0, pairs.findIndex(([h, e]) => f.hi_ids.some(n => h.includes(n)) || f.en_ids.some(n => e.includes(n)))));
  const cell = (ids, texts, lang, key, idKey) => el("div", { lang, class: ids.length ? null : "none" }, ids.length ? ids.map(n => el("p", {}, marked(plain(texts[n]), findings.map((f, i) => ({ words: f[idKey].includes(n) ? f[key] : "", state: choice.get(i) }))))) : el("p", {}, "Nothing here matches"));
  $("rows").replaceChildren(...pairs.map(([h, e], r) => {
    const mine = findings.map((f, i) => i).filter(i => home[i] === r);
    return el("article", { class: mine.length ? "passage has" : "passage" }, el("span", { class: "num" }, String((h[0] ?? e[0]) + 1)), cell(h, hindi, "hi", "hi_words", "hi_ids"), cell(e, english, "en", "en_words", "en_ids"), ...mine.map(i => flag(findings[i], i)));
  }));
  if (!findings.length) $("rows").prepend(el("p", { class: "clear" }, el("b", {}, "No likely errors found. "), result.ai ? "That does not prove the translation is right." : "The basic check does not look at names or meaning, so read those passages yourself."));
  $("reviewed").textContent = findings.length ? `${findings.length} ${findings.length === 1 ? "error" : "errors"}, ${choice.size} reviewed` : "";
  for (const id of ["prev", "next"]) $(id).disabled = !findings.length;
}

function drawAppeal() {
  const { appeal, findings, links } = result;
  latest = trace(result, rejected());
  const doubt = latest.paragraphs.filter(x => x.level).length, chain = new Set(findings.length && choice.get(picked) !== "rejected" ? reach(picked).map(x => x.p) : []);
  $("n-doubt").textContent = appeal.length ? `${doubt} of ${appeal.length}` : ""; $("n-of").textContent = appeal.length ? "appeal paragraphs in doubt" : "No appeal was added to this check";
  $("hint").textContent = !appeal.length ? "" : doubt ? "Reject an error to clear the paragraphs it put in doubt." : "Nothing here rests on a live error.";
  $("appeal").replaceChildren(...appeal.map((text, p) => {
    const { level, reasons } = latest.paragraphs[p];
    return el("article", { class: "para", "data-p": p, "data-level": level, "data-linked": chain.has(p) ? "true" : null, tabindex: "-1" }, el("span", { class: "num" }, String(p + 1)),
      el("div", {}, el("p", {}, marked(plain(text), reasons.map(x => ({ words: x.quote })))),
        reasons.length ? el("ul", {}, reasons.map(x => el("li", {}, x.kind === "relies" ? el("button", { type: "button", "data-go": x.source }, `Error ${x.source + 1}`) : el("button", { type: "button", "data-para": x.source }, `Paragraph ${x.source + 1}`), ` ${x.why} `,
          x.mine ? el("button", { type: "button", "data-unlink": links.indexOf(x) }, "Remove") : null))) : null));
  }));
}

function drawLetter() {
  const list = result.findings.map((f, i) => [f, i]).filter(([, i]) => choice.get(i) === "accepted");
  const text = list.length ? ["Corrections needed in the English translation", "", ...list.flatMap(([f, i], n) => {
    const hit = reach(i).map(x => x.p + 1);
    return [`${n + 1}. ${place(f)}: ${(t => t[0].toLowerCase() + t.slice(1))(NAMES[f.type] || f.type)}`, `Hindi: ${plain(f.hi_quote) || "(nothing)"}`, `English: ${plain(f.en_quote) || "(missing)"}`, `Reason: ${f.why}`, ...(hit.length ? [`Appeal ${hit.length > 1 ? "paragraphs" : "paragraph"} affected: ${words(hit)}`] : []), ""];
  }), "Please compare these passages with the original record and send a corrected translation."].join("\n") : "";
  $("letter").textContent = text; $("letter").hidden = $("copy").hidden = !text; $("letter-empty").hidden = !!text; $("copy").textContent = "Copy note";
}

const draw = () => { drawRecord(); drawAppeal(); drawLetter(); };
const glide = (node, block = "center") => node?.scrollIntoView({ block, behavior: calm ? "auto" : "smooth" });
function view(name) {
  $("result").dataset.view = name; const panel = name === "letter" ? "letter" : "appeal";
  all("[data-view]").forEach(b => b.tagName === "BUTTON" && b.setAttribute("aria-pressed", String(b.closest(".inner-tabs") ? b.dataset.view === panel : b.dataset.view === name)));
  $("letter-pane").hidden = panel !== "letter"; $("appeal-pane").hidden = panel !== "appeal";
}
function pick(i, move = true) {
  const n = result.findings.length; if (!n) return;
  picked = (i + n) % n; drawRecord(); drawAppeal();
  if (!move) return;
  if (innerWidth < 900) view("record");
  glide($(`e${picked}`));
  const first = document.querySelector(".para[data-linked]"), pane = $("appeal-pane");
  if (first && innerWidth >= 900) pane.scrollTo({ top: pane.scrollTop + first.getBoundingClientRect().top - pane.getBoundingClientRect().top - 20, behavior: calm ? "auto" : "smooth" });
}
function choose(i, to) { choice.get(i) === to ? choice.delete(i) : choice.set(i, to); picked = i; draw(); document.querySelector(`#e${i} [data-choose=${to}]`).focus({ preventScroll: true }); }
function openParagraph(p) { view("appeal"); const node = document.querySelector(`.para[data-p="${p}"]`); node.focus({ preventScroll: true }); glide(node); }

function show(data) { result = { ...data, links: [...data.links] }; choice = new Map(); picked = 0; $("only").checked = false; $("rows").classList.remove("only-errors"); view("record"); draw(); all(".scroll").forEach(x => x.scrollTop = 0); }
function tab(mine, fresh = false) {
  const data = mine ? (fresh ? null : own) : sample;
  $("t-own").setAttribute("aria-selected", mine); $("t-sample").setAttribute("aria-selected", !mine);
  $("result").hidden = !data; $("own").hidden = !mine || !!data;
  $("result").setAttribute("aria-labelledby", mine ? "t-own" : "t-sample");
  $("export").hidden = !data; $("again").hidden = !(mine && data);
  $("note").textContent = !data ? "" : !mine ? "A made-up case with five planted errors" : data.ai ? "Confirm each finding with someone who reads both languages" : "Basic check: names and meaning were not checked";
  if (data && data !== shown) { shown = data; show(data); }
}
let shown = null;

$("t-own").onclick = () => tab(true); $("t-sample").onclick = () => tab(false); $("again").onclick = () => tab(true, true);
$("prev").onclick = () => pick(picked - 1); $("next").onclick = () => pick(picked + 1);
$("only").onchange = e => $("rows").classList.toggle("only-errors", e.target.checked);
$("result").addEventListener("click", e => {
  const b = e.target.closest("button"), d = b?.dataset;
  if (!b) { const f = e.target.closest(".flag"); if (f && !e.target.closest("select") && +f.dataset.i !== picked) pick(+f.dataset.i, false); return; }
  if (d.view) view(d.view); else if (d.choose) choose(+d.i, d.choose); else if (d.go) pick(+d.go);
  else if (d.unlink) { result.links.splice(+d.unlink, 1); draw(); }
  else if (d.para) { const f = b.closest(".flag"); if (f) pick(+f.dataset.i, false); openParagraph(+d.para); }
});
$("rows").addEventListener("change", e => {
  const i = e.target.dataset.link; if (i === undefined || e.target.value === "") return;
  const p = +e.target.value; result.links.push({ kind: "relies", paragraph: p, source: +i, quote: "", why: "You linked this.", mine: true }); picked = +i; draw(); openParagraph(p);
});
$("copy").onclick = async () => { try { await navigator.clipboard.writeText($("letter").textContent); $("copy").textContent = "Copied"; } catch { getSelection().selectAllChildren($("letter")); $("copy").textContent = "Selected. Press Ctrl+C"; } };
addEventListener("keydown", e => {
  if (e.key === "Escape") $("export").open = false;
  if (e.ctrlKey || e.metaKey || e.altKey || $("result").hidden || !result?.findings.length || e.target.closest("textarea, select, input:not([type=checkbox])")) return;
  const key = e.key.toLowerCase(), go = { j: 1, k: -1 }[key], to = { a: "accepted", r: "rejected" }[key];
  if (go) pick(picked + go); else if (to) choose(picked, to);
});
addEventListener("click", e => e.target.closest("#export") || ($("export").open = false));

function save(name, text, type) {
  const url = URL.createObjectURL(new Blob([text], { type }));
  el("a", { href: url, download: name }).click(); setTimeout(() => URL.revokeObjectURL(url), 1000); $("export").open = false;
}
$("board").onclick = () => save("moolpath-blackboard.json", JSON.stringify({ board: latest.board, events: latest.events }, null, 2), "application/json");
$("report").onclick = () => {
  const { findings } = result, lines = ["MOOLPATH REPORT", $("note").textContent, "Not legal advice.", ""];
  findings.forEach((f, i) => lines.push(`Error ${i + 1} (${NAMES[f.type] || f.type}) - ${choice.get(i) || "not reviewed"}`, `Hindi: ${f.hi_quote || "(nothing)"}`, `English: ${f.en_quote || "(missing)"}`, `Why: ${f.why}`, ""));
  latest.paragraphs.forEach((x, p) => lines.push(`Appeal paragraph ${p + 1}: ${["stands", "in doubt", "in doubt by knock-on"][x.level]}`, ...x.reasons.map(r => `  ${r.kind === "relies" ? "Error" : "Paragraph"} ${r.source + 1}: ${r.why}`)));
  save("moolpath-report.txt", "\ufeff" + lines.join("\r\n"), "text/plain;charset=utf-8");
};

async function call(url, options) {
  let r; try { r = await fetch(url, options); } catch { throw new Error("Could not reach the server. Check your connection and try again."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw Object.assign(new Error(data.error || "Something went wrong on the server. Please try again."), { status: r.status });
  return data;
}

// The public site has a self-host guide here in place of the form
if ($("own").tagName === "FORM") {
  const form = $("own"), status = form.querySelector(".status"), button = form.querySelector(".send .solid"), max = +form.dataset.max;
  const say = (text, bad) => { status.textContent = text; status.classList.toggle("bad", !!bad); };
  const count = id => { const n = $(id).value.length, c = form.querySelector(`[data-count=${id}]`); c.textContent = `${n.toLocaleString("en")} / ${max.toLocaleString("en")}`; c.classList.toggle("bad", n > max); };
  form.addEventListener("input", e => { if (e.target.tagName === "TEXTAREA") count(e.target.id); });
  form.addEventListener("change", async e => {
    const file = e.target.files?.[0]; if (!file) return;
    const id = e.target.dataset.for;
    try {
      if (file.size > max * 8) return say("That file is too large.", true);
      $(id).value = new TextDecoder("utf-8", { fatal: true }).decode(await file.arrayBuffer()); count(id); say("");
    } catch { say("That file is not plain UTF-8 text. Save it as a .txt file in UTF-8 and try again.", true); } finally { e.target.value = ""; }
  });
  
  form.addEventListener("submit", async e => {
    e.preventDefault(); if (button.disabled) return;
    const texts = { hindi: $("hindi").value, english: $("english").value, appeal: $("appeal-text").value, code: $("code")?.value ?? "" };
    if (!texts.hindi.trim() || !texts.english.trim()) return say("Add both the Hindi original and the English translation.", true);
    button.disabled = true; form.classList.add("busy"); const began = Date.now(); let state = "waiting";
    const clock = setInterval(() => say(`${state === "waiting" ? "Waiting for a free slot" : "Comparing the passages. A page or two often takes a minute"} (${Math.round((Date.now() - began) / 1000)}s)`), 500);
    try {
      const { id } = await call("/api/check", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(texts) });
      let data, misses = 0;
      do {
        await new Promise(r => setTimeout(r, 2000));
        try { data = await call(`/api/check/${id}`); misses = 0; state = data.state; } catch (err) { if (err.status || ++misses > 4) throw err; }
      } while (!data || data.state === "waiting" || data.state === "running");
      if (data.state === "failed") throw new Error(data.error);
      clearInterval(clock); own = data.result; say(""); tab(true);
    } catch (err) { clearInterval(clock); say(err.message, true); } finally { button.disabled = false; form.classList.remove("busy"); }
  });
}
all("[data-copy]").forEach(b => b.onclick = async () => { const code = b.previousElementSibling; try { await navigator.clipboard.writeText(code.textContent); b.textContent = "Copied"; } catch { getSelection().selectAllChildren(code); } });

const wantsOwn = new URLSearchParams(location.search).has("own");
if (wantsOwn) tab(true);
try { sample = await call("/sample.json"); if ($("t-sample").getAttribute("aria-selected") === "true") tab(false); }
catch (err) { $("problem").hidden = false; $("problem").textContent = err.message; }
