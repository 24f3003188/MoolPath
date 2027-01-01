const all = (q, root = document) => [...root.querySelectorAll(q)], moving = document.documentElement.classList.contains("motion");

const burger = document.querySelector(".burger"), menu = open => { document.body.classList.toggle("open", open); burger.setAttribute("aria-expanded", open); };
burger.onclick = () => menu(burger.getAttribute("aria-expanded") !== "true");
addEventListener("keydown", e => e.key === "Escape" && menu(false));

/* Motion. Every distance, angle, spring and delay below is the Protexy demo's own value. */

// One spring step: k stiffness, c damping, m mass
const step = (s, goal, { k, c, m = 1 }, dt) => { for (let i = 0; i < 4; i++) { s.v += (k * (goal - s.x) - c * s.v) / m * dt / 4; s.x += s.v * dt / 4; } };

// Turns a spring into a CSS easing curve and its duration, so the browser can play it
const curves = new Map();
function curve(spring) {
  const key = JSON.stringify(spring); if (curves.has(key)) return curves.get(key);
  const s = { x: 0, v: 0 }, points = [0];
  while (points.length < 400 && (Math.abs(1 - s.x) > .001 || Math.abs(s.v) > .01)) { step(s, 1, spring, 1 / 60); points.push(s.x); }
  const thin = points.filter((_, i) => i % 3 === 0).map(x => +x.toFixed(4));
  const out = { easing: `linear(${[...thin, 1].join(",")})`, duration: points.length * 1000 / 60 };
  curves.set(key, out); return out;
}
const KEYS = { x: 0, y: 0, scale: 1, rotate: 0, rotateX: 0, rotateY: 0, opacity: 1 };
const css = s => `perspective(1200px) translate(${s.x}px,${s.y}px) scale(${s.scale}) rotate(${s.rotate}deg) rotateX(${s.rotateX}deg) rotateY(${s.rotateY}deg)`;
const full = from => ({ ...KEYS, ...from });

// Effects that play once, when the element comes into view
const POP = [{ opacity: 0, scale: .8, y: 24 }, { k: 200, c: 80 }, 200], SLIDE = [{ opacity: 0, x: -80 }, { k: 300, c: 60, m: 1.2 }, 300], RISE = [{ opacity: 0, y: 50 }, { k: 300, c: 60, m: 1.2 }, 300];
const ONCE = [[".hero .btn, .head > .btn, .checks-end .btn, .inner .btn, .cta .btn, .mid .btn, .cube .pill", POP], [".label", SLIDE], [".foot-brand, .foot-links", RISE],
  [".post-card, .stats > div, .award, .faq details, .check-card.full", [{ opacity: 0, y: 60 }, { k: 320, c: 60 }, 200]]];

// Effects tied to scrolling, from the element's top edge entering the screen to its bottom edge entering
const TILT_A = [{ opacity: 0, rotate: 19, rotateX: 40, rotateY: -20, scale: .2, x: 71, y: 106 }, { k: 500, c: 60 }], TILT_B = [{ opacity: 0, rotate: -6, rotateX: -25, rotateY: 23, scale: .3, x: -86, y: -70 }, { k: 500, c: 60 }], GROW = [{ opacity: .6, scale: .4 }, { k: 300, c: 60 }];
const SCROLL = [[".portrait, .sign", [{ opacity: .2, rotateY: -80, scale: .6, x: -190 }, { k: 500, c: 60 }]], [".cube-art, .case-row, .news-grid a, .giant", GROW],
  [".checks .check-card:nth-of-type(-n+2)", TILT_A], [".checks .check-card:nth-of-type(n+3)", TILT_B],
  [".three article:first-child", [{ x: 410 }, { k: 300, c: 100 }]], [".three article:last-child", [{ x: -411 }, { k: 300, c: 100 }]],
  [".grid article:nth-child(1)", [{ x: -70 }, { k: 150, c: 40 }]], [".grid article:nth-child(2), .grid article:nth-child(3)", TILT_A], [".grid article:nth-child(4), .grid article:nth-child(5)", TILT_B], [".grid article:nth-child(6)", [{ x: 70 }, { k: 150, c: 40 }]],
  [".news-grid figure", [{ x: -550 }, { k: 300, c: 60 }]]];

function once(nodes, play, threshold = 0) {
  const seen = new IntersectionObserver(list => list.forEach(x => { if ((x.isIntersecting && x.intersectionRatio >= threshold) || x.boundingClientRect.bottom < 0) { seen.unobserve(x.target); play(x.target); } }), { threshold: [0, threshold] });
  nodes.forEach(n => seen.observe(n));
}

function playOnce() {
  // The header drops in on the first page only, then stays put between pages
  let first = true; try { first = !sessionStorage.seen; sessionStorage.seen = 1; } catch {}
  if (first) document.querySelector(".top").animate([{ opacity: .001, transform: "translateY(-400px)" }, { opacity: 1, transform: "none" }], { ...curve({ k: 200, c: 40 }), fill: "backwards" });
  ONCE.forEach(([q, [from, spring, delay]]) => {
    const nodes = all(q); nodes.forEach(n => n.classList.add("wait"));
    once(nodes, n => {
      const s = full(from), turn = [...n.parentElement.children].filter(x => x.matches(q)).indexOf(n);
      n.animate([{ opacity: s.opacity, transform: css(s) }, { opacity: 1, transform: css(KEYS) }], { ...curve(spring), delay: delay + Math.min(turn, 5) * 100, fill: "backwards" });
      n.classList.remove("wait");
    });
  });
  // Headings and the opening line: words come out of a blur, one after another
  const heads = all("h1, main h2, .cta h2, .hero .stage > p");
  heads.forEach(h => {
    const walk = node => [...node.childNodes].forEach(t => {
      if (t.nodeType === 1) return walk(t);
      t.replaceWith(...t.textContent.split(/(\s+)/).map(w => { if (!w.trim()) return w; const s = document.createElement("span"); s.className = "w wait"; s.textContent = w; return s; }));
    });
    walk(h);
  });
  once(heads, h => all(".w", h).forEach((w, i) => {
    w.animate([{ opacity: .001, filter: "blur(10px)", transform: "translateY(10px)" }, { opacity: 1, filter: "blur(0px)", transform: "none" }], { ...curve({ k: 300, c: 50 }), delay: 400 + i * 50, fill: "backwards" });
    w.classList.remove("wait");
  }), .5);
  once(all(".bars"), n => n.classList.add("in"), .3);
}

function playScroll() {
  const items = SCROLL.flatMap(([q, [from, spring]]) => all(q).map(node => ({ node, from: full(from), spring, s: { x: 0, v: 0 }, last: -1 })));
  if (!items.length) return;
  const top = n => { let y = 0; while (n) { y += n.offsetTop ?? 0; n = n.offsetParent; } return y; };
  items.forEach(i => i.node.classList.add("layer")); // stays on its own layer, so nothing is repainted mid-scroll
  // SVG elements have no offsetTop, so they are measured through their parent
  const measure = () => items.forEach(i => { const box = i.node instanceof SVGElement ? i.node.parentElement : i.node; i.top = top(box); i.height = box.offsetHeight; });
  const goal = i => Math.max(0, Math.min(1, (scrollY + innerHeight - i.top + 4) / i.height));
  const paint = i => {
    const p = Math.abs(i.s.x - 1) < .0005 ? 1 : i.s.x; if (p === i.last) return; i.last = p;
    if (p === 1) { i.node.style.transform = i.node.style.opacity = ""; return; }
    const now = {}; for (const k in KEYS) now[k] = i.from[k] + (KEYS[k] - i.from[k]) * p;
    i.node.style.transform = css(now); i.node.style.opacity = Math.max(0, Math.min(1, now.opacity));
  };
  let frame = 0, before = 0;
  const tick = t => {
    const dt = Math.min(.05, (t - before) / 1000 || .016); before = t; let busy = false;
    for (const i of items) {
      const g = goal(i);
      if (Math.abs(g - i.s.x) < .0005 && Math.abs(i.s.v) < .005) { i.s.x = g; i.s.v = 0; } else { step(i.s, g, i.spring, dt); busy = true; }
      paint(i);
    }
    frame = busy ? requestAnimationFrame(tick) : 0;
  };
  const wake = () => { if (!frame) { before = performance.now(); frame = requestAnimationFrame(tick); } };
  measure(); items.forEach(i => { i.s.x = goal(i); paint(i); });
  addEventListener("scroll", wake, { passive: true }); new ResizeObserver(() => { measure(); wake(); }).observe(document.body);
}

// Large photos appear from the top down in 20px blocks, each time they scroll into view
function playPixels() {
  const noise = (x, y) => { const n = Math.sin(x * 12.9898 + y * 78.233) * 43758.5453; return n - Math.floor(n); };
  all("[data-pixels]").forEach(box => {
    const canvas = document.createElement("canvas"), pen = canvas.getContext("2d"); canvas.className = "pixels"; canvas.setAttribute("aria-hidden", "true"); box.append(canvas);
    // One canvas pixel per block, scaled up by CSS, so each frame costs almost nothing
    const cols = Math.max(1, Math.floor(box.clientWidth / 20)), rows = Math.max(1, Math.round(box.clientHeight / 20)), image = pen.createImageData(cols, rows);
    canvas.width = cols; canvas.height = rows;
    const rand = Float32Array.from({ length: cols * rows }, (_, i) => noise((i % cols) / cols, 1 - (Math.floor(i / cols) + 1) / rows));
    let frame = 0;
    const draw = t => {
      const line = 1.35 - t * 1.7;
      for (let i = 0; i < rand.length; i++) {
        const y = 1 - (Math.floor(i / cols) + 1) / rows, far = Math.abs(y - line); let a = 1;
        if (y >= line) { const e = 1 - far / .2; a = far > .2 ? 0 : e * e * (3 - 2 * e) + rand[i] - (far <= .2 * rand[i] ? 0 : .5); }
        image.data.set([236, 238, 240, Math.max(0, Math.min(1, a)) * 255], i * 4);
      }
      pen.putImageData(image, 0, 0);
    };
    const play = () => { cancelAnimationFrame(frame); const began = performance.now(); const run = now => { const t = Math.min(1, (now - began) / 1600); draw(t); if (t < 1) frame = requestAnimationFrame(run); }; run(began); };
    draw(0);
    new IntersectionObserver(([x]) => { if (x.isIntersecting) play(); else { cancelAnimationFrame(frame); draw(0); } }).observe(box);
  });
}

if (moving) {
  // Like the template, phones and small tablets keep the page still
  if (innerWidth >= 810) playOnce(); else all(".bars").forEach(b => b.classList.add("in"));
  if (innerWidth >= 1100) playScroll();
  playPixels();
  const cube = document.querySelector("[data-words]");
  if (cube) { const words = cube.dataset.words.split("|"), b = cube.querySelector("b"); let i = 0; setInterval(() => { cube.dataset.face = ++i % 3; b.textContent = words[i % words.length]; b.animate([{ opacity: 0 }, { opacity: 1 }], 800); }, 2400); }
}

const contact = document.getElementById("contact-form");
if (contact) {
  all("[data-topic]").forEach(a => a.addEventListener("click", () => contact.topic.value = a.dataset.topic));
  contact.onsubmit = async e => {
    e.preventDefault(); const status = contact.querySelector(".status"), button = contact.querySelector(".btn"); button.disabled = true; status.className = "status"; status.textContent = "Sending";
    try {
      const r = await fetch("/api/contact", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(Object.fromEntries(new FormData(contact))) });
      const data = await r.json(); if (!r.ok) throw new Error(data.error);
      contact.reset(); status.textContent = "Saved. Thank you for writing.";
    } catch (err) { status.classList.add("bad"); status.textContent = err instanceof TypeError || err instanceof SyntaxError ? "The message could not be sent. Please try again." : err.message; }
    button.disabled = false;
  };
}
