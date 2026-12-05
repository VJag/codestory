"""Self-contained HTML renderers for single-file stories and the in-memory Repo Explorer.

Zero external CDN dependencies — works completely offline in light or dark mode.
"""

from __future__ import annotations

import html as html_lib
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from codestory.analyzer import StoryResult

_SHARED_CSS = """
:root {
  --bg: #f8f7f4;
  --panel: #ffffff;
  --panel-alt: #f3f1ec;
  --ink: #191918;
  --mute: #64635e;
  --line: #e4e2dc;
  --hi: #e8f2fc;
  --hiline: #2b7de9;
  --hi-flash: #fff3cd;
  --chk: #fef3dc; --chkt: #7a4505;
  --mth: #e9f5ee; --mtht: #175c36;
  --rul: #eeeafe; --rult: #443399;
  --chg: #fdeaea; --chgt: #8b1e1e;
  --glu: #f0efe9; --glut: #52514c;
  --warn-bg: #fff6e0; --warn-ink: #7a4505; --warn-border: #f0d28c;
  --syn-kw: #7c3aed; --syn-str: #0f766e; --syn-num: #b45309; --syn-com: #8b8a84;
  --radius: 10px;
}
html[data-theme="dark"] {
  --bg: #131312;
  --panel: #1b1b1a;
  --panel-alt: #222220;
  --ink: #eeede8;
  --mute: #9b9990;
  --line: #2e2e2a;
  --hi: #102a46;
  --hiline: #6ba8f5;
  --hi-flash: #3d3214;
  --chk: #3b2606; --chkt: #fbd38d;
  --mth: #103321; --mtht: #86efac;
  --rul: #251d4d; --rult: #c4b5fd;
  --chg: #421414; --chgt: #fca5a5;
  --glu: #272724; --glut: #c2c0b8;
  --warn-bg: #362609; --warn-ink: #fbd38d; --warn-border: #664912;
  --syn-kw: #c084fc; --syn-str: #5eead4; --syn-num: #fbbf24; --syn-com: #75746d;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font: 14.5px/1.55 -apple-system, BlinkMacSystemFont, "Segoe UI", Inter, system-ui, sans-serif;
  -webkit-font-smoothing: antialiased;
}
button, input { font: inherit; color: inherit; }
.topbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 20px;
  background: var(--panel);
  border-bottom: 1px solid var(--line);
  position: sticky;
  top: 0;
  z-index: 20;
}
.title-wrap { display: flex; align-items: center; gap: 10px; min-width: 0; }
.brand {
  font-weight: 700;
  letter-spacing: -0.02em;
  font-size: 15px;
  display: inline-flex;
  align-items: center;
  gap: 6px;
}
.brand-dot {
  width: 9px; height: 9px; border-radius: 50%; background: var(--hiline); display: inline-block;
}
.file-title {
  font-size: 16px;
  font-weight: 600;
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.badges { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.badge {
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 999px;
  background: var(--panel-alt);
  border: 1px solid var(--line);
  color: var(--mute);
  white-space: nowrap;
}
.badge.good { background: var(--mth); color: var(--mtht); border-color: transparent; }
.badge.warn { background: var(--warn-bg); color: var(--warn-ink); border-color: var(--warn-border); }
.actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.btn {
  padding: 5px 10px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: var(--panel);
  cursor: pointer;
  font-size: 12.5px;
  color: var(--ink);
  transition: border-color .15s, background .15s;
}
.btn:hover { border-color: var(--hiline); background: var(--panel-alt); }
.btn.primary { background: var(--hiline); color: #fff; border-color: var(--hiline); }
.btn.primary:hover { opacity: 0.92; }

.story-shell { max-width: 1320px; margin: 0 auto; padding: 18px 20px 44px; }
.summary-card {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 14px 16px;
  margin-bottom: 14px;
}
.summary-text { margin: 0 0 10px; font-size: 15.5px; font-weight: 500; }
.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}
.pills { display: flex; flex-wrap: wrap; gap: 6px; }
.pill {
  font-size: 12px;
  padding: 3px 9px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--panel);
  color: var(--mute);
  cursor: pointer;
}
.pill.active { border-color: var(--hiline); background: var(--hi); color: var(--ink); font-weight: 600; }
.kbd-hint { font-size: 12px; color: var(--mute); }
.kbd-hint kbd {
  font: 11px ui-monospace, Menlo, Consolas, monospace;
  padding: 1px 5px;
  border: 1px solid var(--line);
  border-radius: 4px;
  background: var(--panel-alt);
}

.grid {
  display: grid;
  grid-template-columns: minmax(0, 0.95fr) minmax(0, 1.35fr);
  gap: 16px;
  align-items: start;
}
@media (max-width: 860px) { .grid { grid-template-columns: 1fr; } }

.steps-col { display: flex; flex-direction: column; gap: 8px; }
.step {
  display: flex;
  gap: 10px;
  padding: 11px 13px;
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--panel);
  cursor: pointer;
  text-align: left;
  width: 100%;
  transition: border-color .12s, background .12s, transform .08s;
}
.step:hover { border-color: var(--hiline); }
.step.on { border-color: var(--hiline); background: var(--hi); box-shadow: 0 0 0 1px var(--hiline) inset; }
.step:focus-visible { outline: 2px solid var(--hiline); outline-offset: 1px; }
.step-num {
  font: 11.5px/1.6 ui-monospace, Menlo, Consolas, monospace;
  color: var(--mute);
  min-width: 20px;
  text-align: right;
  user-select: none;
}
.step-body { flex: 1; min-width: 0; }
.step-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 4px; }
.step-lines {
  font: 11.5px ui-monospace, Menlo, Consolas, monospace;
  color: var(--mute);
  white-space: nowrap;
}
.step-text { font-size: 14px; line-height: 1.45; }
.tag {
  font-size: 11.5px;
  font-weight: 600;
  padding: 1.5px 8px;
  border-radius: 6px;
  white-space: nowrap;
}
.t-check { background: var(--chk); color: var(--chkt); }
.t-math { background: var(--mth); color: var(--mtht); }
.t-rule { background: var(--rul); color: var(--rult); }
.t-changes { background: var(--chg); color: var(--chgt); }
.t-glue { background: var(--glu); color: var(--glut); }
.note {
  font-size: 12.5px;
  margin-top: 6px;
  padding: 5px 8px;
  border-radius: 6px;
  background: var(--warn-bg);
  color: var(--warn-ink);
  border: 1px solid var(--warn-border);
}

.code-panel {
  position: sticky;
  top: 64px;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  overflow: hidden;
}
.code-scroll {
  padding: 8px 0;
  overflow: auto;
  max-height: calc(100vh - 110px);
}
.ln {
  display: flex;
  font: 13px/1.6 ui-monospace, "SF Mono", Menlo, Consolas, monospace;
  white-space: pre;
  color: var(--mute);
  cursor: pointer;
  padding-right: 14px;
  border-left: 3px solid transparent;
}
.ln:hover { background: var(--panel-alt); }
.ln b {
  font-weight: 400;
  width: 48px;
  flex: none;
  text-align: right;
  padding-right: 12px;
  color: var(--mute);
  opacity: 0.55;
  user-select: none;
}
.ln.on { background: var(--hi); color: var(--ink); border-left-color: var(--hiline); }
.ln.on b { opacity: 1; color: var(--hiline); font-weight: 600; }
.ln.flash { background: var(--hi-flash); color: var(--ink); }
.ln.uncov b { color: var(--warn-ink); opacity: 0.9; }

.syn-kw { color: var(--syn-kw); font-weight: 500; }
.syn-str { color: var(--syn-str); }
.syn-num { color: var(--syn-num); }
.syn-com { color: var(--syn-com); font-style: italic; }

.section-card {
  margin-top: 16px;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 13px 16px;
}
.section-card h2 {
  font-size: 12.5px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--mute);
  margin: 0 0 9px;
}
.chips { display: flex; gap: 7px; flex-wrap: wrap; align-items: center; }
.chip {
  padding: 5px 10px;
  border-radius: 7px;
  background: var(--panel-alt);
  border: 1px solid var(--line);
  font: 12.5px ui-monospace, Menlo, Consolas, monospace;
}
.arrow { color: var(--mute); font-size: 13px; }
.unc-chip {
  padding: 2px 7px;
  border-radius: 6px;
  border: 1px solid var(--warn-border);
  background: var(--warn-bg);
  color: var(--warn-ink);
  font: 12px ui-monospace, Menlo, Consolas, monospace;
  cursor: pointer;
}
.unc-chip:hover { filter: brightness(0.95); }
.empty-state {
  text-align: center;
  color: var(--mute);
  padding: 48px 20px;
  background: var(--panel);
  border: 1px dashed var(--line);
  border-radius: var(--radius);
}
"""

_SHARED_JS = r"""
(function() {
  const prefDark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
  const saved = localStorage.getItem("codestory_theme");
  document.documentElement.dataset.theme = saved || (prefDark ? "dark" : "light");
})();

function toggleTheme() {
  const cur = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
  document.documentElement.dataset.theme = cur;
  localStorage.setItem("codestory_theme", cur);
}

function escapeHtml(str) {
  return str.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

function highlightLine(raw, lang) {
  if (!raw) return " ";
  const lineComments = (lang && lang.line_comments) || [];
  const kwSet = new Set((lang && lang.keywords) || []);
  let out = "";
  let i = 0;
  const n = raw.length;

  while (i < n) {
    let matchedCom = false;
    for (const c of lineComments) {
      if (c && raw.startsWith(c, i)) {
        out += '<span class="syn-com">' + escapeHtml(raw.slice(i)) + '</span>';
        i = n;
        matchedCom = true;
        break;
      }
    }
    if (matchedCom) break;

    const ch = raw[i];
    if (ch === '"' || ch === "'" || ch === "`") {
      const q = ch;
      let j = i + 1;
      while (j < n) {
        if (raw[j] === "\\" && j + 1 < n) { j += 2; continue; }
        if (raw[j] === q) { j++; break; }
        j++;
      }
      out += '<span class="syn-str">' + escapeHtml(raw.slice(i, j)) + '</span>';
      i = j;
      continue;
    }

    if (/[0-9]/.test(ch) && (i === 0 || !/[A-Za-z0-9_]/.test(raw[i - 1]))) {
      let j = i;
      while (j < n && /[0-9a-fA-FxX._]/.test(raw[j])) j++;
      out += '<span class="syn-num">' + escapeHtml(raw.slice(i, j)) + '</span>';
      i = j;
      continue;
    }

    if (/[A-Za-z_@]/.test(ch)) {
      let j = i;
      while (j < n && /[A-Za-z0-9_@-]/.test(raw[j])) j++;
      const word = raw.slice(i, j);
      if (kwSet.has(word)) {
        out += '<span class="syn-kw">' + escapeHtml(word) + '</span>';
      } else {
        out += escapeHtml(word);
      }
      i = j;
      continue;
    }

    out += escapeHtml(ch);
    i++;
  }
  return out;
}

function storyToMarkdown(data) {
  const st = data.story;
  const lines = [
    `# ${data.title} (${data.language.name})`,
    "",
    st.summary || "",
    "",
    "## Walkthrough",
    "",
  ];
  st.steps.forEach((s, idx) => {
    const rng = s.lines.map(([a, b]) => (a === b ? `L${a}` : `L${a}-${b}`)).join(", ");
    lines.push(`${idx + 1}. **[${s.tag}]** (${rng}) ${s.text}`);
    if (s.doubt) lines.push(`   - _Note:_ ${s.doubt}`);
    (s.flags || []).forEach(f => lines.push(`   - _Verify:_ ${f}`));
  });
  if (st.example_run && st.example_run.length) {
    lines.push("", "## Example run", "", st.example_run.join(" -> "));
  }
  return lines.join("\n");
}

function mountStory(container, data) {
  const st = data.story;
  const offset = data.line_offset || 0;
  const uncoveredSet = new Set(st.uncovered || []);
  let activeTag = "all";
  let activeIdx = 0;

  // Map line number -> list of step indices covering it
  const lineToSteps = new Map();
  st.steps.forEach((step, idx) => {
    step.lines.forEach(([a, b]) => {
      for (let ln = a; ln <= b; ln++) {
        if (!lineToSteps.has(ln)) lineToSteps.set(ln, []);
        lineToSteps.get(ln).push(idx);
      }
    });
  });

  // Tag counts
  const tagCounts = { all: st.steps.length };
  ["check", "math", "rule", "changes data", "glue"].forEach(t => { tagCounts[t] = 0; });
  st.steps.forEach(s => { tagCounts[s.tag] = (tagCounts[s.tag] || 0) + 1; });

  container.innerHTML = `
    <div class="summary-card">
      <p class="summary-text" id="cs-sum"></p>
      <div class="toolbar">
        <div class="pills" id="cs-pills"></div>
        <div class="kbd-hint">Keys: <kbd>j</kbd>/<kbd>k</kbd> step · click any line to jump · <kbd>t</kbd> theme</div>
      </div>
    </div>
    <div class="grid">
      <div class="steps-col" id="cs-steps"></div>
      <div class="code-panel"><div class="code-scroll" id="cs-code" aria-label="Source code"></div></div>
    </div>
    <div id="cs-run"></div>
    <div id="cs-unc"></div>
  `;

  container.querySelector("#cs-sum").textContent = st.summary || "(No summary)";

  // Render code lines
  const codeEl = container.querySelector("#cs-code");
  const lineEls = new Map();
  data.lines.forEach((text, idx) => {
    const ln = idx + 1 + offset;
    const row = document.createElement("div");
    row.className = "ln" + (uncoveredSet.has(ln) ? " uncov" : "");
    row.dataset.n = String(ln);
    const num = document.createElement("b");
    num.textContent = String(ln);
    const span = document.createElement("span");
    span.innerHTML = highlightLine(text, data.language);
    row.append(num, span);
    row.addEventListener("click", () => {
      const owners = lineToSteps.get(ln);
      if (!owners || !owners.length) {
        row.classList.add("flash");
        setTimeout(() => row.classList.remove("flash"), 700);
        return;
      }
      // Prefer an owner currently visible, else clear filter
      let target = owners.find(i => activeTag === "all" || st.steps[i].tag === activeTag);
      if (target === undefined) {
        setFilter("all");
        target = owners[0];
      }
      pick(target, { scrollStep: true, scrollCode: false });
    });
    codeEl.append(row);
    lineEls.set(ln, row);
  });

  // Render filter pills
  const pillsEl = container.querySelector("#cs-pills");
  const tagOrder = ["all", "check", "math", "rule", "changes data", "glue"];
  const pillEls = new Map();
  tagOrder.forEach(tag => {
    if (tag !== "all" && !tagCounts[tag]) return;
    const p = document.createElement("button");
    p.type = "button";
    p.className = "pill" + (tag === "all" ? " active" : "");
    p.textContent = `${tag} (${tagCounts[tag] || 0})`;
    p.addEventListener("click", () => setFilter(tag));
    pillsEl.append(p);
    pillEls.set(tag, p);
  });

  // Render steps
  const stepsEl = container.querySelector("#cs-steps");
  const stepEls = [];
  st.steps.forEach((step, idx) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "step";
    btn.dataset.idx = String(idx);
    btn.dataset.tag = step.tag;

    const num = document.createElement("span");
    num.className = "step-num";
    num.textContent = String(idx + 1);

    const body = document.createElement("div");
    body.className = "step-body";

    const head = document.createElement("div");
    head.className = "step-head";
    const tg = document.createElement("span");
    tg.className = "tag t-" + step.tag.split(" ")[0];
    tg.textContent = step.tag;
    const rng = document.createElement("span");
    rng.className = "step-lines";
    rng.textContent = step.lines.map(([a, b]) => (a === b ? `L${a}` : `L${a}–${b}`)).join(", ");
    head.append(tg, rng);

    const tx = document.createElement("div");
    tx.className = "step-text";
    tx.textContent = step.text;
    body.append(head, tx);

    if (step.doubt) {
      const d = document.createElement("div");
      d.className = "note";
      d.textContent = "Note: " + step.doubt;
      body.append(d);
    }
    (step.flags || []).forEach(flag => {
      const d = document.createElement("div");
      d.className = "note";
      d.textContent = "Verify: " + flag;
      body.append(d);
    });

    btn.append(num, body);
    btn.addEventListener("click", () => pick(idx, { scrollStep: false, scrollCode: true }));
    stepsEl.append(btn);
    stepEls.push(btn);
  });

  function visibleIndices() {
    return st.steps.map((_, i) => i).filter(i => activeTag === "all" || st.steps[i].tag === activeTag);
  }

  function setFilter(tag) {
    activeTag = tag;
    pillEls.forEach((el, k) => el.classList.toggle("active", k === tag));
    stepEls.forEach((el, idx) => {
      el.style.display = (tag === "all" || st.steps[idx].tag === tag) ? "" : "none";
    });
    const vis = visibleIndices();
    if (vis.length && !vis.includes(activeIdx)) {
      pick(vis[0], { scrollStep: false, scrollCode: true });
    }
  }

  function pick(idx, opts = { scrollStep: false, scrollCode: true }) {
    if (!st.steps[idx]) return;
    activeIdx = idx;
    stepEls.forEach((el, j) => el.classList.toggle("on", j === idx));
    if (opts.scrollStep && stepEls[idx]) {
      stepEls[idx].scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    const onLines = new Set();
    st.steps[idx].lines.forEach(([a, b]) => { for (let k = a; k <= b; k++) onLines.add(k); });
    let firstEl = null;
    lineEls.forEach((el, ln) => {
      const hit = onLines.has(ln);
      el.classList.toggle("on", hit);
      if (hit && !firstEl) firstEl = el;
    });
    if (opts.scrollCode && firstEl) {
      firstEl.scrollIntoView({ block: "center", behavior: "smooth" });
    }
  }

  if (st.steps.length) pick(0, { scrollStep: false, scrollCode: false });

  // Example run
  const runHost = container.querySelector("#cs-run");
  if (st.example_run && st.example_run.length) {
    const card = document.createElement("div");
    card.className = "section-card";
    const h = document.createElement("h2");
    h.textContent = "Example run";
    const chips = document.createElement("div");
    chips.className = "chips";
    st.example_run.forEach((item, idx) => {
      if (idx) {
        const arr = document.createElement("span");
        arr.className = "arrow";
        arr.textContent = "\u2192";
        arr.setAttribute("aria-hidden", "true");
        chips.append(arr);
      }
      const chip = document.createElement("span");
      chip.className = "chip";
      chip.textContent = item;
      chips.append(chip);
    });
    card.append(h, chips);
    runHost.append(card);
  }

  // Uncovered lines (clickable to inspect)
  const uncHost = container.querySelector("#cs-unc");
  if (st.uncovered && st.uncovered.length) {
    const card = document.createElement("div");
    card.className = "section-card";
    const h = document.createElement("h2");
    h.textContent = `Uncovered meaningful lines (${st.uncovered.length}) — click to inspect`;
    const chips = document.createElement("div");
    chips.className = "chips";
    st.uncovered.forEach(ln => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "unc-chip";
      btn.textContent = `L${ln}`;
      btn.addEventListener("click", () => {
        const row = lineEls.get(ln);
        if (row) {
          row.scrollIntoView({ block: "center", behavior: "smooth" });
          row.classList.add("flash");
          setTimeout(() => row.classList.remove("flash"), 900);
        }
      });
      chips.append(btn);
    });
    card.append(h, chips);
    uncHost.append(card);
  }

  return {
    next() {
      const vis = visibleIndices();
      if (!vis.length) return;
      const pos = vis.indexOf(activeIdx);
      const nxt = vis[(pos + 1) % vis.length];
      pick(nxt, { scrollStep: true, scrollCode: true });
    },
    prev() {
      const vis = visibleIndices();
      if (!vis.length) return;
      const pos = vis.indexOf(activeIdx);
      const prv = vis[(pos - 1 + vis.length) % vis.length];
      pick(prv, { scrollStep: true, scrollCode: true });
    },
    resetFilter() { setFilter("all"); },
  };
}
"""


def render_story_html(result: StoryResult) -> str:
    """Render a complete, self-contained single-file Story View HTML page."""
    payload = result.to_payload()
    safe_json = json.dumps(payload).replace("</", "<\\/")
    title_esc = html_lib.escape(result.title)
    stats = result.story.get("stats") or {}
    cov = stats.get("coverage_pct", 100)
    cov_cls = "good" if cov >= 85 else "warn"
    warns = stats.get("warning_count", 0)
    warn_badge = f'<span class="badge warn">{warns} verify flag{"s" if warns != 1 else ""}</span>' if warns else ""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title_esc} — CodeStory</title>
<style>{_SHARED_CSS}</style>
</head>
<body>
<header class="topbar">
  <div class="title-wrap">
    <span class="brand"><span class="brand-dot"></span>CodeStory</span>
    <span style="color:var(--line)">/</span>
    <h1 class="file-title">{title_esc}</h1>
    <div class="badges">
      <span class="badge">{html_lib.escape(result.language.name)}</span>
      <span class="badge">{html_lib.escape(payload["meta"]["model"])}</span>
      <span class="badge {cov_cls}">{cov}% covered</span>
      {warn_badge}
    </div>
  </div>
  <div class="actions">
    <button type="button" class="btn" id="btn-copy">Copy Markdown</button>
    <button type="button" class="btn" id="btn-download">Download HTML</button>
    <button type="button" class="btn" id="btn-theme">Theme</button>
  </div>
</header>
<main class="story-shell" id="mount"></main>
<script>
{_SHARED_JS}
const DATA = {safe_json};
const ctrl = mountStory(document.getElementById("mount"), DATA);

document.getElementById("btn-theme").addEventListener("click", toggleTheme);
document.getElementById("btn-copy").addEventListener("click", async (e) => {{
  await navigator.clipboard.writeText(storyToMarkdown(DATA));
  const b = e.currentTarget;
  const orig = b.textContent;
  b.textContent = "Copied!";
  setTimeout(() => b.textContent = orig, 1400);
}});
document.getElementById("btn-download").addEventListener("click", () => {{
  const blob = new Blob([document.documentElement.outerHTML], {{ type: "text/html;charset=utf-8" }});
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = DATA.title + ".story.html";
  a.click();
  URL.revokeObjectURL(a.href);
}});

document.addEventListener("keydown", (e) => {{
  if (e.target && ["INPUT", "TEXTAREA"].includes(e.target.tagName)) return;
  if (e.key === "j" || e.key === "ArrowDown") {{ e.preventDefault(); ctrl.next(); }}
  else if (e.key === "k" || e.key === "ArrowUp") {{ e.preventDefault(); ctrl.prev(); }}
  else if (e.key === "t") {{ toggleTheme(); }}
  else if (e.key === "Escape") {{ ctrl.resetFilter(); }}
}});
</script>
</body>
</html>"""


def render_explorer_html(
    *,
    root_name: str,
    default_model: str,
    default_offline: bool,
    default_api_base: str = "",
) -> str:
    """Render the in-memory Repo Explorer SPA (browse any language files, explain on click)."""
    root_esc = html_lib.escape(root_name)
    model_esc = html_lib.escape(default_model)
    base_esc = html_lib.escape(default_api_base)
    offline_checked = "checked" if default_offline else ""

    explorer_css = """
.explorer-layout {
  display: grid;
  grid-template-columns: 290px minmax(0, 1fr);
  min-height: calc(100vh - 56px);
}
@media (max-width: 900px) { .explorer-layout { grid-template-columns: 1fr; } }
.sidebar {
  background: var(--panel);
  border-right: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  max-height: calc(100vh - 56px);
  position: sticky;
  top: 56px;
}
.sidebar-head {
  padding: 12px;
  border-bottom: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.search-input {
  width: 100%;
  padding: 7px 10px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: var(--bg);
  font-size: 13px;
}
.search-input:focus { outline: 2px solid var(--hiline); border-color: transparent; }
.lang-pills { display: flex; flex-wrap: wrap; gap: 4px; max-height: 70px; overflow-y: auto; }
.lang-pill {
  font-size: 11px;
  padding: 2px 7px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--panel-alt);
  color: var(--mute);
  cursor: pointer;
}
.lang-pill.active { background: var(--hi); border-color: var(--hiline); color: var(--ink); font-weight: 600; }
.file-list { overflow-y: auto; flex: 1; padding: 6px; }
.file-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  text-align: left;
  padding: 7px 9px;
  border: 1px solid transparent;
  border-radius: 7px;
  background: transparent;
  cursor: pointer;
  font-size: 13px;
}
.file-item:hover { background: var(--panel-alt); }
.file-item.active { background: var(--hi); border-color: var(--hiline); }
.file-path { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file-meta { font-size: 11px; color: var(--mute); white-space: nowrap; }
.model-input {
  padding: 4px 8px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: var(--bg);
  font-size: 12.5px;
  width: 210px;
}
.endpoint-bar {
  display: none;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  padding: 9px 20px;
  background: var(--panel-alt);
  border-bottom: 1px solid var(--line);
  font-size: 12.5px;
}
.endpoint-bar.open { display: flex; }
.endpoint-bar input {
  padding: 4px 8px;
  border: 1px solid var(--line);
  border-radius: 6px;
  background: var(--panel);
  font-size: 12.5px;
  width: 240px;
}
.endpoint-note { color: var(--mute); font-size: 12px; }
.chk-label { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; color: var(--mute); cursor: pointer; }
.spinner {
  display: inline-block; width: 14px; height: 14px;
  border: 2px solid var(--line); border-top-color: var(--hiline);
  border-radius: 50%; animation: spin .7s linear infinite; vertical-align: middle; margin-right: 6px;
}
@keyframes spin { to { transform: rotate(360deg); } }
"""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{root_esc} — CodeStory Explorer</title>
<style>{_SHARED_CSS}{explorer_css}</style>
</head>
<body>
<header class="topbar">
  <div class="title-wrap">
    <span class="brand"><span class="brand-dot"></span>CodeStory</span>
    <span style="color:var(--line)">/</span>
    <h1 class="file-title" id="exp-title">{root_esc}</h1>
    <div class="badges" id="exp-badges"></div>
  </div>
  <div class="actions">
    <input class="model-input" id="exp-model" value="{model_esc}" title="Any LiteLLM model (e.g. gemini/gemini-3.5-flash-lite, anthropic/claude-sonnet-4-5, openai/gpt-5, ollama/qwen2.5-coder:7b)">
    <button type="button" class="btn" id="btn-endpoint" title="Optional custom API base URL & session API key">Key / Base</button>
    <label class="chk-label"><input type="checkbox" id="exp-offline" {offline_checked}> Offline</label>
    <button type="button" class="btn" id="btn-refresh" title="Regenerate bypassing in-memory cache">Regenerate</button>
    <button type="button" class="btn" id="btn-copy">Copy MD</button>
    <button type="button" class="btn" id="btn-export">Download HTML</button>
    <button type="button" class="btn" id="btn-theme">Theme</button>
  </div>
</header>
<div class="endpoint-bar" id="endpoint-bar">
  <label>API Base <input id="exp-base" value="{base_esc}" placeholder="https://api.example.com/v1 or http://localhost:11434"></label>
  <label>API Key <input id="exp-key" type="password" placeholder="Optional override (kept in memory only)" autocomplete="off"></label>
  <span class="endpoint-note">Leave blank to use your .env / provider credentials. Sent via header, never saved to disk.</span>
</div>

<div class="explorer-layout">
  <aside class="sidebar">
    <div class="sidebar-head">
      <input class="search-input" id="file-search" placeholder="Filter files (press /)…">
      <div class="lang-pills" id="lang-pills"></div>
    </div>
    <div class="file-list" id="file-list"></div>
  </aside>
  <main class="story-shell" id="mount">
    <div class="empty-state">Select any file on the left to generate its story in memory.</div>
  </main>
</div>

<script>
{_SHARED_JS}
let allFiles = [];
let langFilter = "all";
let currentFile = null;
let currentData = null;
let currentCtrl = null;

const titleEl = document.getElementById("exp-title");
const badgesEl = document.getElementById("exp-badges");
const modelEl = document.getElementById("exp-model");
const baseEl = document.getElementById("exp-base");
const keyEl = document.getElementById("exp-key");
const endpointBarEl = document.getElementById("endpoint-bar");
const offlineEl = document.getElementById("exp-offline");
const searchEl = document.getElementById("file-search");
const listEl = document.getElementById("file-list");
const langPillsEl = document.getElementById("lang-pills");
const mountEl = document.getElementById("mount");

document.getElementById("btn-theme").addEventListener("click", toggleTheme);
document.getElementById("btn-endpoint").addEventListener("click", () => {{
  endpointBarEl.classList.toggle("open");
}});

function renderFileList() {{
  const q = searchEl.value.trim().toLowerCase();
  listEl.innerHTML = "";
  const filtered = allFiles.filter(f => {{
    if (langFilter !== "all" && f.lang !== langFilter) return false;
    if (q && !f.path.toLowerCase().includes(q) && !f.lang.toLowerCase().includes(q)) return false;
    return true;
  }});
  if (!filtered.length) {{
    listEl.innerHTML = '<div style="padding:14px;color:var(--mute);font-size:13px">No matching files.</div>';
    return;
  }}
  filtered.forEach(f => {{
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "file-item" + (f.path === currentFile ? " active" : "");
    btn.innerHTML = `<span class="file-path" title="${{escapeHtml(f.path)}}">${{escapeHtml(f.path)}}</span><span class="file-meta">${{escapeHtml(f.lang)}} · ${{f.lines}}L</span>`;
    btn.addEventListener("click", () => openFile(f.path, false));
    listEl.append(btn);
  }});
}}

function renderLangPills() {{
  const counts = {{}};
  allFiles.forEach(f => {{ counts[f.lang] = (counts[f.lang] || 0) + 1; }});
  const langs = Object.keys(counts).sort((a, b) => counts[b] - counts[a]);
  langPillsEl.innerHTML = "";
  ["all", ...langs].forEach(lg => {{
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "lang-pill" + (langFilter === lg ? " active" : "");
    btn.textContent = lg === "all" ? `All (${{allFiles.length}})` : `${{lg}} (${{counts[lg]}})`;
    btn.addEventListener("click", () => {{ langFilter = lg; renderLangPills(); renderFileList(); }});
    langPillsEl.append(btn);
  }});
}}

function requestHeaders() {{
  const h = {{}};
  const k = keyEl.value.trim();
  if (k) h["X-CodeStory-API-Key"] = k;
  return h;
}}

async function openFile(relPath, refresh) {{
  currentFile = relPath;
  renderFileList();
  titleEl.textContent = relPath;
  badgesEl.innerHTML = '<span class="badge"><span class="spinner"></span>Analyzing…</span>';
  mountEl.innerHTML = '<div class="empty-state"><span class="spinner"></span>Building story for <b>' + escapeHtml(relPath) + '</b> in memory…</div>';

  const params = new URLSearchParams({{
    file: relPath,
    offline: offlineEl.checked ? "1" : "0",
    model: modelEl.value.trim(),
    api_base: baseEl.value.trim(),
    refresh: refresh ? "1" : "0",
  }});
  try {{
    const resp = await fetch("/api/story?" + params.toString(), {{ headers: requestHeaders() }});
    const data = await resp.json();
    if (!resp.ok) throw new Error(data.error || "Request failed");
    currentData = data;
    const stats = data.story.stats || {{}};
    const cov = stats.coverage_pct ?? 100;
    const covCls = cov >= 85 ? "good" : "warn";
    const cacheTag = data.meta.cached ? "cached" : `${{data.meta.elapsed_ms}}ms`;
    const warns = stats.warning_count || 0;
    badgesEl.innerHTML = `
      <span class="badge">${{escapeHtml(data.language.name)}}</span>
      <span class="badge">${{escapeHtml(data.meta.model)}}</span>
      <span class="badge ${{covCls}}">${{cov}}% covered</span>
      <span class="badge">${{cacheTag}}</span>
      ${{warns ? `<span class="badge warn">${{warns}} verify</span>` : ""}}
    `;
    currentCtrl = mountStory(mountEl, data);
  }} catch (err) {{
    badgesEl.innerHTML = '<span class="badge warn">Error</span>';
    mountEl.innerHTML = '<div class="empty-state"><b>Could not build story:</b><br>' + escapeHtml(err.message) + '</div>';
  }}
}}

document.getElementById("btn-refresh").addEventListener("click", () => {{
  if (currentFile) openFile(currentFile, true);
}});
offlineEl.addEventListener("change", () => {{
  if (currentFile) openFile(currentFile, false);
}});
document.getElementById("btn-copy").addEventListener("click", async (e) => {{
  if (!currentData) return;
  await navigator.clipboard.writeText(storyToMarkdown(currentData));
  const b = e.currentTarget;
  const orig = b.textContent;
  b.textContent = "Copied!";
  setTimeout(() => b.textContent = orig, 1400);
}});
document.getElementById("btn-export").addEventListener("click", async () => {{
  if (!currentFile) return;
  const params = new URLSearchParams({{
    file: currentFile,
    offline: offlineEl.checked ? "1" : "0",
    model: modelEl.value.trim(),
    api_base: baseEl.value.trim(),
  }});
  const resp = await fetch("/api/export?" + params.toString(), {{ headers: requestHeaders() }});
  if (!resp.ok) return;
  const blob = await resp.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = currentFile.split("/").pop() + ".story.html";
  a.click();
  URL.revokeObjectURL(a.href);
}});

searchEl.addEventListener("input", renderFileList);

document.addEventListener("keydown", (e) => {{
  if (e.target && ["INPUT", "TEXTAREA"].includes(e.target.tagName)) {{
    if (e.key === "Escape") e.target.blur();
    return;
  }}
  if (e.key === "/") {{ e.preventDefault(); searchEl.focus(); }}
  else if ((e.key === "j" || e.key === "ArrowDown") && currentCtrl) {{ e.preventDefault(); currentCtrl.next(); }}
  else if ((e.key === "k" || e.key === "ArrowUp") && currentCtrl) {{ e.preventDefault(); currentCtrl.prev(); }}
  else if (e.key === "t") {{ toggleTheme(); }}
  else if (e.key === "Escape" && currentCtrl) {{ currentCtrl.resetFilter(); }}
}});

(async function init() {{
  const resp = await fetch("/api/files");
  const data = await resp.json();
  allFiles = data.files || [];
  renderLangPills();
  renderFileList();
  if (allFiles.length) {{
    openFile(allFiles[0].path, false);
  }}
}})();
</script>
</body>
</html>"""
