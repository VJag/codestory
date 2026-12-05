"""Self-contained HTML renderers for single-file stories and the in-memory Repo Explorer.

Features:
- Editorial typography (Plus Jakarta Sans + JetBrains Mono with crisp system fallbacks).
- Curved SVG connector linking the active step to its highlighted code lines.
- Color-coded gutter rails, focus-dimming, font sizing (A-/A+), wrap toggle, copy snippet.
- Comprehension tracking (Got it / Needs clarity) with live progress bar & localStorage persistence.
- Live inline "Ask for more explanation" tutor (quick-ask chips + custom Q&A via POST /api/explain).
"""

from __future__ import annotations

import html as html_lib
import json
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from codestory.analyzer import StoryResult

_FONT_LINKS = (
    '<link rel="preconnect" href="https://fonts.googleapis.com">'
    '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
    '<link href="https://fonts.googleapis.com/css2?family=JetBrains+Mono:ital,wght@0,400;0,500;0,600;1,400&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap" rel="stylesheet">'
)

_SHARED_CSS = """
:root {
  --font-sans: "Plus Jakarta Sans", -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI", system-ui, sans-serif;
  --font-mono: "JetBrains Mono", "SF Mono", ui-monospace, Menlo, Consolas, monospace;
  --code-size: 13.5px;

  --bg: #f6f5f1;
  --panel: #ffffff;
  --panel-alt: #f1efe9;
  --panel-elev: #ffffff;
  --ink: #17181c;
  --mute: #646770;
  --line: #e4e2da;
  --line-soft: #eeece6;
  --shadow: 0 1px 2px rgba(15, 23, 42, 0.04), 0 6px 20px rgba(15, 23, 42, 0.04);

  --accent: #2563eb;
  --accent-soft: rgba(37, 99, 235, 0.09);
  --accent-ring: rgba(37, 99, 235, 0.25);
  --hi: #edf4ff;
  --hi-border: #3b82f6;
  --hi-flash: #fef08a;

  --ok: #15803d;
  --ok-bg: #ecfdf3;
  --ok-border: #bbf7d0;
  --conf: #b45309;
  --conf-bg: #fffbeb;
  --conf-border: #fde68a;

  --chk: #fef3c7; --chkt: #92400e; --chk-rail: #f59e0b;
  --mth: #dcfce7; --mtht: #166534; --mth-rail: #22c55e;
  --rul: #ede9fe; --rult: #5b21b6; --rul-rail: #8b5cf6;
  --chg: #fee2e2; --chgt: #991b1b; --chg-rail: #ef4444;
  --glu: #f1f5f9; --glut: #475569; --glu-rail: #94a3b8;

  --warn-bg: #fff8e6; --warn-ink: #854d0e; --warn-border: #f3d27a;
  --syn-kw: #7c3aed; --syn-str: #0f766e; --syn-num: #c2410c; --syn-com: #8b919d;
  --radius: 12px;
}

html[data-theme="dark"] {
  --bg: #0d1016;
  --panel: #141821;
  --panel-alt: #1a1f2b;
  --panel-elev: #181d28;
  --ink: #eef1f7;
  --mute: #949cb0;
  --line: #252b3b;
  --line-soft: #1d2230;
  --shadow: 0 2px 6px rgba(0, 0, 0, 0.35), 0 12px 32px rgba(0, 0, 0, 0.35);

  --accent: #60a5fa;
  --accent-soft: rgba(96, 165, 250, 0.13);
  --accent-ring: rgba(96, 165, 250, 0.32);
  --hi: rgba(59, 130, 246, 0.17);
  --hi-border: #60a5fa;
  --hi-flash: rgba(250, 204, 21, 0.25);

  --ok: #4ade80;
  --ok-bg: rgba(34, 197, 94, 0.14);
  --ok-border: rgba(74, 222, 128, 0.3);
  --conf: #fbbf24;
  --conf-bg: rgba(245, 158, 11, 0.14);
  --conf-border: rgba(251, 191, 36, 0.32);

  --chk: rgba(245, 158, 11, 0.18); --chkt: #fcd34d; --chk-rail: #f59e0b;
  --mth: rgba(34, 197, 94, 0.17); --mtht: #86efac; --mth-rail: #22c55e;
  --rul: rgba(139, 92, 246, 0.20); --rult: #c4b5fd; --rul-rail: #a78bfa;
  --chg: rgba(239, 68, 68, 0.19); --chgt: #fca5a5; --chg-rail: #f87171;
  --glu: rgba(148, 163, 184, 0.16); --glut: #cbd5e1; --glu-rail: #64748b;

  --warn-bg: rgba(245, 158, 11, 0.12); --warn-ink: #fcd34d; --warn-border: rgba(251, 191, 36, 0.28);
  --syn-kw: #c084fc; --syn-str: #5eead4; --syn-num: #fbbf24; --syn-com: #6b7388;
}

* { box-sizing: border-box; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--ink);
  font: 14.5px/1.55 var(--font-sans);
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
}
button, input { font: inherit; color: inherit; }

/* Top Bar */
.topbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 22px;
  background: var(--panel);
  border-bottom: 1px solid var(--line);
  position: sticky;
  top: 0;
  z-index: 30;
  backdrop-filter: blur(10px);
}
.title-wrap { display: flex; align-items: center; gap: 10px; min-width: 0; }
.brand {
  font-weight: 700;
  letter-spacing: -0.025em;
  font-size: 15px;
  display: inline-flex;
  align-items: center;
  gap: 7px;
}
.brand-dot {
  width: 9px; height: 9px; border-radius: 50%;
  background: linear-gradient(135deg, #3b82f6, #8b5cf6);
  box-shadow: 0 0 0 3px var(--accent-soft);
  display: inline-block;
}
.file-title {
  font-size: 15.5px;
  font-weight: 600;
  letter-spacing: -0.015em;
  margin: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.badges { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.badge {
  font-size: 11.5px;
  font-weight: 500;
  padding: 2.5px 9px;
  border-radius: 999px;
  background: var(--panel-alt);
  border: 1px solid var(--line);
  color: var(--mute);
  white-space: nowrap;
}
.badge.good { background: var(--ok-bg); color: var(--ok); border-color: var(--ok-border); }
.badge.warn { background: var(--warn-bg); color: var(--warn-ink); border-color: var(--warn-border); }
.actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.btn {
  padding: 5.5px 11px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
  cursor: pointer;
  font-size: 12.5px;
  font-weight: 500;
  color: var(--ink);
  transition: border-color .15s, background .15s, transform .08s;
}
.btn:hover { border-color: var(--accent); background: var(--panel-alt); }
.btn:active { transform: translateY(0.5px); }
.btn.primary { background: var(--accent); color: #fff; border-color: var(--accent); }
.btn.primary:hover { filter: brightness(1.06); }
.btn.ghost { border-color: transparent; background: transparent; color: var(--mute); }
.btn.ghost:hover { background: var(--panel-alt); color: var(--ink); }
.btn.sm { padding: 3.5px 8px; font-size: 11.5px; border-radius: 6px; }
.btn.active-toggle { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); }

/* Shell & Summary */
.story-shell { max-width: 1420px; margin: 0 auto; padding: 18px 22px 54px; }
.summary-card {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 16px 18px;
  margin-bottom: 16px;
  box-shadow: var(--shadow);
}
.summary-top {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
  margin-bottom: 12px;
}
.summary-text {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  letter-spacing: -0.015em;
  line-height: 1.45;
  flex: 1 1 380px;
}

/* Comprehension Progress Meter */
.progress-box {
  min-width: 240px;
  background: var(--panel-alt);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 9px 12px;
}
.progress-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  font-size: 12px;
  margin-bottom: 6px;
}
.progress-counts { font-weight: 600; color: var(--ink); }
.progress-sub { color: var(--mute); }
.progress-track {
  height: 7px;
  border-radius: 999px;
  background: var(--line);
  overflow: hidden;
  display: flex;
}
.progress-ok { background: var(--ok); transition: width .25s ease; }
.progress-conf { background: var(--conf); transition: width .25s ease; }

.toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding-top: 10px;
  border-top: 1px solid var(--line-soft);
}
.filter-groups { display: flex; flex-wrap: wrap; align-items: center; gap: 10px; }
.pills { display: flex; flex-wrap: wrap; gap: 5px; align-items: center; }
.divider-v { width: 1px; height: 18px; background: var(--line); }
.pill {
  font-size: 12px;
  font-weight: 500;
  padding: 3.5px 10px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--panel);
  color: var(--mute);
  cursor: pointer;
  transition: all .12s;
}
.pill:hover { border-color: var(--accent); color: var(--ink); }
.pill.active { border-color: var(--accent); background: var(--accent-soft); color: var(--accent); font-weight: 600; }
.kbd-hint { font-size: 11.5px; color: var(--mute); }
.kbd-hint kbd {
  font: 11px var(--font-mono);
  padding: 1px 5px;
  border: 1px solid var(--line);
  border-radius: 4px;
  background: var(--panel-alt);
}

/* Main Split Grid + SVG Connector */
.grid-stage { position: relative; }
.connector-svg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
  z-index: 6;
  overflow: visible;
}
.grid {
  display: grid;
  grid-template-columns: minmax(0, 0.96fr) minmax(0, 1.34fr);
  gap: 28px;
  align-items: start;
}
@media (max-width: 920px) {
  .grid { grid-template-columns: 1fr; gap: 16px; }
  .connector-svg { display: none; }
}

/* Step Cards */
.steps-col { display: flex; flex-direction: column; gap: 10px; }
.step-card {
  border: 1px solid var(--line);
  border-radius: var(--radius);
  background: var(--panel);
  box-shadow: var(--shadow);
  transition: border-color .15s, box-shadow .15s, background .15s, opacity .15s;
  overflow: hidden;
}
.step-card:hover { border-color: var(--hi-border); }
.step-card.on {
  border-color: var(--hi-border);
  box-shadow: 0 0 0 2px var(--accent-ring), var(--shadow);
}
.step-card.status-understood {
  border-left: 3.5px solid var(--ok);
}
.step-card.status-understood:not(.on) { opacity: 0.84; }
.step-card.status-understood:not(.on):hover { opacity: 1; }
.step-card.status-confused {
  border-left: 3.5px solid var(--conf);
}

.step-main {
  display: flex;
  gap: 11px;
  padding: 12px 14px 10px;
  cursor: pointer;
}
.step-card.on .step-main { background: var(--hi); }
.step-num {
  font: 600 11.5px/1 var(--font-mono);
  font-variant-numeric: tabular-nums;
  width: 24px;
  height: 24px;
  border-radius: 7px;
  background: var(--panel-alt);
  border: 1px solid var(--line);
  color: var(--mute);
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  margin-top: 1px;
}
.step-card.on .step-num { background: var(--accent); color: #fff; border-color: var(--accent); }
.step-card.status-understood .step-num { background: var(--ok-bg); color: var(--ok); border-color: var(--ok-border); }
.step-card.status-confused .step-num { background: var(--conf-bg); color: var(--conf); border-color: var(--conf-border); }

.step-body { flex: 1; min-width: 0; }
.step-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  margin-bottom: 5px;
}
.step-head-left { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.step-lines {
  font: 500 11.5px var(--font-mono);
  font-variant-numeric: tabular-nums;
  color: var(--mute);
  background: var(--panel-alt);
  padding: 1.5px 7px;
  border-radius: 5px;
  white-space: nowrap;
}
.step-text {
  font-size: 14.25px;
  font-weight: 500;
  line-height: 1.5;
  color: var(--ink);
}
.tag {
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.01em;
  padding: 2px 8px;
  border-radius: 6px;
  white-space: nowrap;
}
.t-check { background: var(--chk); color: var(--chkt); }
.t-math { background: var(--mth); color: var(--mtht); }
.t-rule { background: var(--rul); color: var(--rult); }
.t-changes { background: var(--chg); color: var(--chgt); }
.t-glue { background: var(--glu); color: var(--glut); }

.status-pill {
  font-size: 11px;
  font-weight: 600;
  padding: 1.5px 7px;
  border-radius: 999px;
}
.status-pill.ok { background: var(--ok-bg); color: var(--ok); border: 1px solid var(--ok-border); }
.status-pill.conf { background: var(--conf-bg); color: var(--conf); border: 1px solid var(--conf-border); }

.note {
  font-size: 12.5px;
  margin-top: 7px;
  padding: 6px 9px;
  border-radius: 7px;
  background: var(--warn-bg);
  color: var(--warn-ink);
  border: 1px solid var(--warn-border);
}

/* Step Comprehension Footer */
.step-footer {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 7px 14px 9px 49px;
  border-top: 1px solid var(--line-soft);
  background: var(--panel);
  flex-wrap: wrap;
}
.step-actions { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.act-btn {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 12px;
  font-weight: 500;
  padding: 3.5px 9px;
  border-radius: 7px;
  border: 1px solid var(--line);
  background: var(--panel);
  color: var(--mute);
  cursor: pointer;
  transition: all .12s;
}
.act-btn:hover { color: var(--ink); border-color: var(--accent); background: var(--panel-alt); }
.act-btn.ok-on { background: var(--ok-bg); color: var(--ok); border-color: var(--ok-border); font-weight: 600; }
.act-btn.conf-on { background: var(--conf-bg); color: var(--conf); border-color: var(--conf-border); font-weight: 600; }
.act-btn.ask-on { background: var(--accent-soft); color: var(--accent); border-color: var(--accent); font-weight: 600; }

/* Inline Deeper Explanation Drawer */
.explain-drawer {
  display: none;
  padding: 12px 14px 14px 14px;
  border-top: 1px solid var(--line);
  background: var(--panel-alt);
}
.explain-drawer.open { display: block; }
.quick-asks { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 9px; }
.quick-chip {
  font-size: 11.5px;
  font-weight: 500;
  padding: 4px 9px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--panel);
  color: var(--ink);
  cursor: pointer;
  transition: all .12s;
}
.quick-chip:hover { border-color: var(--accent); color: var(--accent); background: var(--accent-soft); }
.ask-form { display: flex; gap: 6px; }
.ask-input {
  flex: 1;
  min-width: 0;
  padding: 7px 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--panel);
  font-size: 13px;
}
.ask-input:focus { outline: 2px solid var(--accent-ring); border-color: var(--accent); }
.qa-thread { display: flex; flex-direction: column; gap: 9px; margin-top: 10px; }
.qa-item {
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: 9px;
  padding: 10px 12px;
  font-size: 13.25px;
}
.qa-q {
  font-size: 12px;
  font-weight: 600;
  color: var(--accent);
  margin-bottom: 6px;
}
.qa-ans { line-height: 1.55; margin: 0; }
.qa-lbl {
  margin: 8px 0 0;
  padding: 0 0 0 16px;
  font-size: 12.5px;
  color: var(--ink);
}
.qa-lbl li { margin-bottom: 3px; line-height: 1.5; }
.qa-example {
  margin-top: 8px;
  padding: 7px 10px;
  border-radius: 7px;
  background: var(--panel-alt);
  border: 1px solid var(--line);
  font: 12px/1.5 var(--font-mono);
  white-space: pre-wrap;
}
.qa-gotcha {
  margin-top: 8px;
  padding: 6px 9px;
  border-radius: 7px;
  background: var(--warn-bg);
  color: var(--warn-ink);
  border: 1px solid var(--warn-border);
  font-size: 12.5px;
}
.qa-meta {
  margin-top: 8px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 11.5px;
  color: var(--mute);
}

/* Code Panel (IDE-inspired chrome + nice lines) */
.code-panel {
  position: sticky;
  top: 66px;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  box-shadow: var(--shadow);
  overflow: hidden;
}
.code-chrome {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 9px 14px;
  background: var(--panel-alt);
  border-bottom: 1px solid var(--line);
}
.code-chrome-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
.win-dots { display: inline-flex; gap: 5px; }
.win-dots i { width: 9px; height: 9px; border-radius: 50%; display: block; opacity: 0.7; }
.win-dots i:nth-child(1) { background: #ef4444; }
.win-dots i:nth-child(2) { background: #f59e0b; }
.win-dots i:nth-child(3) { background: #22c55e; }
.code-fname {
  font: 600 12.5px var(--font-mono);
  color: var(--ink);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.code-range-badge {
  font: 500 11.5px var(--font-mono);
  font-variant-numeric: tabular-nums;
  padding: 2px 8px;
  border-radius: 6px;
  background: var(--accent-soft);
  color: var(--accent);
}
.code-chrome-right { display: flex; align-items: center; gap: 5px; }

.code-scroll {
  padding: 10px 0;
  overflow: auto;
  max-height: calc(100vh - 140px);
  scroll-behavior: smooth;
}
.code-scroll.focus-dim .ln:not(.on) { opacity: 0.48; }
.code-scroll.focus-dim .ln:not(.on):hover { opacity: 0.92; }
.code-scroll.wrap-on .ln { white-space: pre-wrap; word-break: break-word; }

.ln {
  display: flex;
  align-items: stretch;
  font: 400 var(--code-size)/1.68 var(--font-mono);
  font-variant-numeric: tabular-nums;
  white-space: pre;
  color: var(--ink);
  cursor: pointer;
  padding-right: 16px;
  border-left: 3.5px solid transparent;
  transition: background .12s, opacity .15s, border-color .12s;
}
.ln.rail-check { border-left-color: color-mix(in srgb, var(--chk-rail) 45%, transparent); }
.ln.rail-math { border-left-color: color-mix(in srgb, var(--mth-rail) 45%, transparent); }
.ln.rail-rule { border-left-color: color-mix(in srgb, var(--rul-rail) 45%, transparent); }
.ln.rail-changes { border-left-color: color-mix(in srgb, var(--chg-rail) 45%, transparent); }
.ln.rail-glue { border-left-color: color-mix(in srgb, var(--glu-rail) 40%, transparent); }

.ln:hover { background: var(--panel-alt); }
.ln b {
  font-weight: 400;
  width: 54px;
  flex: none;
  text-align: right;
  padding-right: 14px;
  margin-right: 6px;
  color: var(--mute);
  opacity: 0.6;
  user-select: none;
  border-right: 1px solid var(--line-soft);
}
.ln span.code-txt { flex: 1; padding-left: 8px; }
.ln.on {
  background: var(--hi);
  border-left-color: var(--hi-border) !important;
  opacity: 1 !important;
}
.ln.on b {
  opacity: 1;
  color: var(--accent);
  font-weight: 600;
  border-right-color: var(--accent-ring);
}
.ln.flash { background: var(--hi-flash) !important; opacity: 1 !important; }
.ln.uncov b { color: var(--warn-ink); opacity: 0.95; }

.syn-kw { color: var(--syn-kw); font-weight: 500; }
.syn-str { color: var(--syn-str); }
.syn-num { color: var(--syn-num); }
.syn-com { color: var(--syn-com); font-style: italic; }

/* Bottom Cards */
.section-card {
  margin-top: 18px;
  background: var(--panel);
  border: 1px solid var(--line);
  border-radius: var(--radius);
  padding: 14px 18px;
  box-shadow: var(--shadow);
}
.section-card h2 {
  font-size: 12px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.06em;
  color: var(--mute);
  margin: 0 0 10px;
}
.chips { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; }
.chip {
  padding: 6px 11px;
  border-radius: 8px;
  background: var(--panel-alt);
  border: 1px solid var(--line);
  font: 12.5px var(--font-mono);
}
.arrow { color: var(--accent); font-weight: 600; font-size: 14px; }
.unc-chip {
  padding: 3px 8px;
  border-radius: 6px;
  border: 1px solid var(--warn-border);
  background: var(--warn-bg);
  color: var(--warn-ink);
  font: 500 12px var(--font-mono);
  cursor: pointer;
}
.unc-chip:hover { filter: brightness(0.95); }
.empty-state {
  text-align: center;
  color: var(--mute);
  padding: 56px 24px;
  background: var(--panel);
  border: 1px dashed var(--line);
  border-radius: var(--radius);
}
.spinner {
  display: inline-block; width: 13px; height: 13px;
  border: 2px solid var(--line); border-top-color: var(--accent);
  border-radius: 50%; animation: spin .7s linear infinite; vertical-align: middle; margin-right: 6px;
}
@keyframes spin { to { transform: rotate(360deg); } }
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
  return String(str).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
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

function storyToMarkdown(data, statuses) {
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
    const mark = statuses && statuses[idx] === "understood" ? " [Got it]" : statuses && statuses[idx] === "confused" ? " [Needs clarity]" : "";
    lines.push(`${idx + 1}. **[${s.tag}]** (${rng})${mark} ${s.text}`);
    if (s.doubt) lines.push(`   - _Note:_ ${s.doubt}`);
    (s.flags || []).forEach(f => lines.push(`   - _Verify:_ ${f}`));
  });
  if (st.example_run && st.example_run.length) {
    lines.push("", "## Example run", "", st.example_run.join(" -> "));
  }
  return lines.join("\n");
}

function mountStory(container, data, options = {}) {
  const st = data.story;
  const offset = data.line_offset || 0;
  const uncoveredSet = new Set(st.uncovered || []);
  const storageKey = "codestory_progress:" + (data.path || data.title) + ":" + data.lines.length;

  let activeTag = "all";
  let activeStatusFilter = "all"; // all | unreviewed | confused | understood
  let activeIdx = 0;
  let focusDim = true;
  let wrapLines = false;
  let codeSize = parseFloat(localStorage.getItem("codestory_codesize") || "13.5");
  document.documentElement.style.setProperty("--code-size", codeSize + "px");

  // Load saved comprehension status map: { [stepIdx]: "understood" | "confused" }
  let statuses = {};
  try {
    statuses = JSON.parse(localStorage.getItem(storageKey) || "{}") || {};
  } catch (_) { statuses = {}; }

  function saveStatuses() {
    try { localStorage.setItem(storageKey, JSON.stringify(statuses)); } catch (_) {}
  }

  // Map line -> owning steps and primary semantic tag (for colored gutter rails)
  const lineToSteps = new Map();
  const linePrimaryTag = new Map();
  st.steps.forEach((step, idx) => {
    const railKey = step.tag.split(" ")[0];
    step.lines.forEach(([a, b]) => {
      for (let ln = a; ln <= b; ln++) {
        if (!lineToSteps.has(ln)) lineToSteps.set(ln, []);
        lineToSteps.get(ln).push(idx);
        if (!linePrimaryTag.has(ln)) linePrimaryTag.set(ln, railKey);
      }
    });
  });

  const tagCounts = { all: st.steps.length };
  ["check", "math", "rule", "changes data", "glue"].forEach(t => { tagCounts[t] = 0; });
  st.steps.forEach(s => { tagCounts[s.tag] = (tagCounts[s.tag] || 0) + 1; });

  container.innerHTML = `
    <div class="summary-card">
      <div class="summary-top">
        <p class="summary-text" id="cs-sum"></p>
        <div class="progress-box">
          <div class="progress-head">
            <span class="progress-counts" id="cs-prog-text"></span>
            <button type="button" class="btn ghost sm" id="cs-reset-prog" title="Clear Got it / Needs clarity marks">Reset</button>
          </div>
          <div class="progress-track">
            <div class="progress-ok" id="cs-prog-ok" style="width:0%"></div>
            <div class="progress-conf" id="cs-prog-conf" style="width:0%"></div>
          </div>
        </div>
      </div>
      <div class="toolbar">
        <div class="filter-groups">
          <div class="pills" id="cs-status-pills"></div>
          <span class="divider-v"></span>
          <div class="pills" id="cs-pills"></div>
        </div>
        <div class="kbd-hint">
          <kbd>j</kbd>/<kbd>k</kbd> step · <kbd>g</kbd> got it · <kbd>c</kbd> ask deeper · <kbd>f</kbd> focus · <kbd>t</kbd> theme
        </div>
      </div>
    </div>

    <div class="grid-stage" id="cs-stage">
      <svg class="connector-svg" id="cs-conn" aria-hidden="true"></svg>
      <div class="grid">
        <div class="steps-col" id="cs-steps"></div>
        <div class="code-panel" id="cs-code-panel">
          <div class="code-chrome">
            <div class="code-chrome-left">
              <span class="win-dots"><i></i><i></i><i></i></span>
              <span class="code-fname" id="cs-code-fname"></span>
              <span class="code-range-badge" id="cs-code-range"></span>
            </div>
            <div class="code-chrome-right">
              <button type="button" class="btn sm active-toggle" id="cs-focus-btn" title="Dim non-active lines (f)">Focus</button>
              <button type="button" class="btn sm" id="cs-wrap-btn" title="Toggle line wrap">Wrap</button>
              <button type="button" class="btn sm" id="cs-font-dec" title="Smaller code font">A-</button>
              <button type="button" class="btn sm" id="cs-font-inc" title="Larger code font">A+</button>
              <button type="button" class="btn sm" id="cs-copy-lines" title="Copy highlighted lines">Copy lines</button>
            </div>
          </div>
          <div class="code-scroll focus-dim" id="cs-code" aria-label="Source code"></div>
        </div>
      </div>
    </div>
    <div id="cs-run"></div>
    <div id="cs-unc"></div>
  `;

  container.querySelector("#cs-sum").textContent = st.summary || "(No summary)";
  container.querySelector("#cs-code-fname").textContent = data.title;

  const stageEl = container.querySelector("#cs-stage");
  const connSvg = container.querySelector("#cs-conn");
  const codeEl = container.querySelector("#cs-code");
  const rangeBadgeEl = container.querySelector("#cs-code-range");

  // Code pane controls
  const focusBtn = container.querySelector("#cs-focus-btn");
  function toggleFocus() {
    focusDim = !focusDim;
    codeEl.classList.toggle("focus-dim", focusDim);
    focusBtn.classList.toggle("active-toggle", focusDim);
  }
  focusBtn.addEventListener("click", toggleFocus);

  const wrapBtn = container.querySelector("#cs-wrap-btn");
  wrapBtn.addEventListener("click", () => {
    wrapLines = !wrapLines;
    codeEl.classList.toggle("wrap-on", wrapLines);
    wrapBtn.classList.toggle("active-toggle", wrapLines);
    requestAnimationFrame(drawConnector);
  });

  container.querySelector("#cs-font-dec").addEventListener("click", () => {
    codeSize = Math.max(11, +(codeSize - 1).toFixed(1));
    document.documentElement.style.setProperty("--code-size", codeSize + "px");
    localStorage.setItem("codestory_codesize", String(codeSize));
    requestAnimationFrame(drawConnector);
  });
  container.querySelector("#cs-font-inc").addEventListener("click", () => {
    codeSize = Math.min(19, +(codeSize + 1).toFixed(1));
    document.documentElement.style.setProperty("--code-size", codeSize + "px");
    localStorage.setItem("codestory_codesize", String(codeSize));
    requestAnimationFrame(drawConnector);
  });
  container.querySelector("#cs-copy-lines").addEventListener("click", async (e) => {
    const step = st.steps[activeIdx];
    if (!step) return;
    const picked = [];
    step.lines.forEach(([a, b]) => {
      for (let ln = a; ln <= b; ln++) {
        const raw = data.lines[ln - 1 - offset];
        if (raw !== undefined) picked.push(raw);
      }
    });
    await navigator.clipboard.writeText(picked.join("\n"));
    const b = e.currentTarget;
    const prev = b.textContent;
    b.textContent = "Copied!";
    setTimeout(() => b.textContent = prev, 1300);
  });

  // Render code lines with semantic gutter rails
  const lineEls = new Map();
  data.lines.forEach((text, idx) => {
    const ln = idx + 1 + offset;
    const row = document.createElement("div");
    const rail = linePrimaryTag.get(ln);
    row.className = "ln" + (rail ? " rail-" + rail : "") + (uncoveredSet.has(ln) ? " uncov" : "");
    row.dataset.n = String(ln);
    const num = document.createElement("b");
    num.textContent = String(ln);
    const span = document.createElement("span");
    span.className = "code-txt";
    span.innerHTML = highlightLine(text, data.language);
    row.append(num, span);
    row.addEventListener("click", () => {
      const owners = lineToSteps.get(ln);
      if (!owners || !owners.length) {
        row.classList.add("flash");
        setTimeout(() => row.classList.remove("flash"), 700);
        return;
      }
      let target = owners.find(i => stepMatchesFilters(i));
      if (target === undefined) {
        activeTag = "all";
        activeStatusFilter = "all";
        applyFilters();
        target = owners[0];
      }
      pick(target, { scrollStep: true, scrollCode: false });
    });
    codeEl.append(row);
    lineEls.set(ln, row);
  });

  // Render semantic tag filter pills
  const pillsEl = container.querySelector("#cs-pills");
  const tagOrder = ["all", "check", "math", "rule", "changes data", "glue"];
  const pillEls = new Map();
  tagOrder.forEach(tag => {
    if (tag !== "all" && !tagCounts[tag]) return;
    const p = document.createElement("button");
    p.type = "button";
    p.className = "pill" + (tag === "all" ? " active" : "");
    p.textContent = `${tag} (${tagCounts[tag] || 0})`;
    p.addEventListener("click", () => { activeTag = tag; applyFilters(); });
    pillsEl.append(p);
    pillEls.set(tag, p);
  });

  // Render comprehension status pills
  const statusPillsEl = container.querySelector("#cs-status-pills");
  const statusPillDefs = [
    ["all", "All"],
    ["unreviewed", "Unreviewed"],
    ["confused", "Needs clarity"],
    ["understood", "Got it"],
  ];
  const statusPillEls = new Map();
  statusPillDefs.forEach(([key, label]) => {
    const p = document.createElement("button");
    p.type = "button";
    p.className = "pill" + (key === "all" ? " active" : "");
    p.dataset.label = label;
    p.textContent = label;
    p.addEventListener("click", () => { activeStatusFilter = key; applyFilters(); });
    statusPillsEl.append(p);
    statusPillEls.set(key, p);
  });

  // Quick-ask presets for "Ask for more explanation"
  const QUICK_PROMPTS = [
    ["Explain simply", "Explain this part simply as if I am seeing this codebase for the first time."],
    ["Line-by-line", "Walk through these exact lines one by one and explain what each line does."],
    ["Concrete example", "Trace a concrete realistic input through these lines and show the exact values at each step."],
    ["Edge cases", "What subtle bugs, edge cases, or assumptions should I watch out for in these lines?"],
  ];

  // Render Step Cards with comprehension & inline tutor drawers
  const stepsEl = container.querySelector("#cs-steps");
  const stepCards = [];
  const stepRefs = [];

  async function askExplanation(idx, question, drawerEl, threadEl) {
    const step = st.steps[idx];
    const q = (question || "").trim() || QUICK_PROMPTS[0][1];

    const loading = document.createElement("div");
    loading.className = "qa-item";
    loading.innerHTML = `<div class="qa-q">${escapeHtml(q)}</div><div><span class="spinner"></span>Thinking through these lines…</div>`;
    threadEl.append(loading);
    loading.scrollIntoView({ block: "nearest", behavior: "smooth" });

    if (window.location.protocol === "file:") {
      loading.innerHTML = `<div class="qa-q">${escapeHtml(q)}</div><p class="qa-ans">Live follow-up explanations require running CodeStory in memory (<code>codestory &lt;file&gt;</code>) rather than opening a static saved HTML file.</p>`;
      return;
    }

    const reqBody = {
      step_text: step.text,
      lines: step.lines,
      question: q,
      offline: options.getOffline ? options.getOffline() : !!(data.meta && data.meta.offline),
    };
    if (options.getFile) reqBody.file = options.getFile();
    if (options.getModel) reqBody.model = options.getModel();
    if (options.getApiBase) reqBody.api_base = options.getApiBase();

    const headers = Object.assign({ "Content-Type": "application/json" }, options.getHeaders ? options.getHeaders() : {});

    try {
      const resp = await fetch("/api/explain", {
        method: "POST",
        headers,
        body: JSON.stringify(reqBody),
      });
      const ans = await resp.json();
      if (!resp.ok) throw new Error(ans.error || "Explanation request failed");

      let lblHtml = "";
      if (ans.line_by_line && ans.line_by_line.length) {
        lblHtml = '<ul class="qa-lbl">' + ans.line_by_line.map(x => `<li>${escapeHtml(x)}</li>`).join("") + '</ul>';
      }
      const exHtml = ans.example ? `<div class="qa-example"><b>Example:</b>\n${escapeHtml(ans.example)}</div>` : "";
      const gotchaHtml = ans.gotcha ? `<div class="qa-gotcha"><b>Watch out:</b> ${escapeHtml(ans.gotcha)}</div>` : "";

      loading.innerHTML = `
        <div class="qa-q">${escapeHtml(q)}</div>
        <p class="qa-ans">${escapeHtml(ans.answer || "(No explanation returned)")}</p>
        ${lblHtml}
        ${exHtml}
        ${gotchaHtml}
        <div class="qa-meta">
          <span>${escapeHtml(ans.model || "")} · ${ans.elapsed_ms || 0}ms</span>
          <button type="button" class="act-btn ok-on qa-got-it">✓ Got it now</button>
        </div>
      `;
      loading.querySelector(".qa-got-it").addEventListener("click", () => {
        setStepStatus(idx, "understood");
        drawerEl.classList.remove("open");
        stepRefs[idx].askBtn.classList.remove("ask-on");
        requestAnimationFrame(drawConnector);
      });
      requestAnimationFrame(drawConnector);
    } catch (err) {
      loading.innerHTML = `<div class="qa-q">${escapeHtml(q)}</div><div class="qa-gotcha"><b>Error:</b> ${escapeHtml(err.message)}</div>`;
    }
  }

  st.steps.forEach((step, idx) => {
    const card = document.createElement("div");
    card.className = "step-card";
    card.dataset.idx = String(idx);

    const rngLabel = step.lines.map(([a, b]) => (a === b ? `L${a}` : `L${a}–${b}`)).join(", ");

    const main = document.createElement("div");
    main.className = "step-main";

    const num = document.createElement("span");
    num.className = "step-num";
    num.textContent = String(idx + 1);

    const body = document.createElement("div");
    body.className = "step-body";

    const head = document.createElement("div");
    head.className = "step-head";
    const headLeft = document.createElement("div");
    headLeft.className = "step-head-left";
    const tg = document.createElement("span");
    tg.className = "tag t-" + step.tag.split(" ")[0];
    tg.textContent = step.tag;
    const statusPill = document.createElement("span");
    statusPill.className = "status-pill";
    statusPill.style.display = "none";
    headLeft.append(tg, statusPill);

    const rng = document.createElement("span");
    rng.className = "step-lines";
    rng.textContent = rngLabel;
    head.append(headLeft, rng);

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

    main.append(num, body);
    main.addEventListener("click", () => pick(idx, { scrollStep: false, scrollCode: true }));

    // Footer actions: Got it | Needs clarity | Ask deeper
    const footer = document.createElement("div");
    footer.className = "step-footer";
    const actGroup = document.createElement("div");
    actGroup.className = "step-actions";

    const okBtn = document.createElement("button");
    okBtn.type = "button";
    okBtn.className = "act-btn";
    okBtn.textContent = "✓ Got it";

    const confBtn = document.createElement("button");
    confBtn.type = "button";
    confBtn.className = "act-btn";
    confBtn.textContent = "? Needs clarity";

    const askBtn = document.createElement("button");
    askBtn.type = "button";
    askBtn.className = "act-btn";
    askBtn.textContent = "Ask deeper";

    actGroup.append(okBtn, confBtn, askBtn);
    footer.append(actGroup);

    // Inline explanation drawer
    const drawer = document.createElement("div");
    drawer.className = "explain-drawer";

    const quickRow = document.createElement("div");
    quickRow.className = "quick-asks";
    const thread = document.createElement("div");
    thread.className = "qa-thread";

    QUICK_PROMPTS.forEach(([label, promptText]) => {
      const chip = document.createElement("button");
      chip.type = "button";
      chip.className = "quick-chip";
      chip.textContent = label;
      chip.addEventListener("click", () => askExplanation(idx, promptText, drawer, thread));
      quickRow.append(chip);
    });

    const form = document.createElement("form");
    form.className = "ask-form";
    const input = document.createElement("input");
    input.className = "ask-input";
    input.placeholder = `Ask anything about ${rngLabel}…`;
    const submitBtn = document.createElement("button");
    submitBtn.type = "submit";
    submitBtn.className = "btn primary sm";
    submitBtn.textContent = "Ask";
    form.append(input, submitBtn);
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const q = input.value.trim();
      if (!q) return;
      input.value = "";
      askExplanation(idx, q, drawer, thread);
    });

    drawer.append(quickRow, form, thread);

    okBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const next = statuses[idx] === "understood" ? null : "understood";
      setStepStatus(idx, next);
      if (next === "understood") {
        drawer.classList.remove("open");
        askBtn.classList.remove("ask-on");
      }
      requestAnimationFrame(drawConnector);
    });

    confBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      const next = statuses[idx] === "confused" ? null : "confused";
      setStepStatus(idx, next);
      pick(idx, { scrollStep: false, scrollCode: true });
      if (next === "confused") {
        drawer.classList.add("open");
        askBtn.classList.add("ask-on");
        input.focus();
      }
      requestAnimationFrame(drawConnector);
    });

    askBtn.addEventListener("click", (e) => {
      e.stopPropagation();
      pick(idx, { scrollStep: false, scrollCode: true });
      const opening = !drawer.classList.contains("open");
      drawer.classList.toggle("open", opening);
      askBtn.classList.toggle("ask-on", opening);
      if (opening) input.focus();
      requestAnimationFrame(drawConnector);
    });

    card.append(main, footer, drawer);
    stepsEl.append(card);
    stepCards.push(card);
    stepRefs.push({ card, okBtn, confBtn, askBtn, statusPill, drawer, input, num });
  });

  function setStepStatus(idx, val) {
    if (val) statuses[idx] = val;
    else delete statuses[idx];
    saveStatuses();
    syncStepVisual(idx);
    updateProgress();
    applyFilters();
  }

  function syncStepVisual(idx) {
    const ref = stepRefs[idx];
    const s = statuses[idx] || null;
    ref.card.classList.toggle("status-understood", s === "understood");
    ref.card.classList.toggle("status-confused", s === "confused");
    ref.okBtn.classList.toggle("ok-on", s === "understood");
    ref.confBtn.classList.toggle("conf-on", s === "confused");
    if (s === "understood") {
      ref.statusPill.textContent = "✓ Got it";
      ref.statusPill.className = "status-pill ok";
      ref.statusPill.style.display = "";
      ref.num.textContent = "✓";
    } else if (s === "confused") {
      ref.statusPill.textContent = "? Needs clarity";
      ref.statusPill.className = "status-pill conf";
      ref.statusPill.style.display = "";
      ref.num.textContent = "?";
    } else {
      ref.statusPill.style.display = "none";
      ref.num.textContent = String(idx + 1);
    }
  }

  function updateProgress() {
    const total = st.steps.length || 1;
    let ok = 0, conf = 0;
    st.steps.forEach((_, i) => {
      if (statuses[i] === "understood") ok++;
      else if (statuses[i] === "confused") conf++;
    });
    const unrev = st.steps.length - ok - conf;
    const pct = Math.round((ok / total) * 100);
    container.querySelector("#cs-prog-text").innerHTML =
      `${ok}/${st.steps.length} understood <span class="progress-sub">(${pct}%${conf ? ` · ${conf} unclear` : ""})</span>`;
    container.querySelector("#cs-prog-ok").style.width = `${(ok / total) * 100}%`;
    container.querySelector("#cs-prog-conf").style.width = `${(conf / total) * 100}%`;

    const counts = { all: st.steps.length, unreviewed: unrev, confused: conf, understood: ok };
    statusPillEls.forEach((el, k) => {
      el.textContent = `${el.dataset.label} (${counts[k]})`;
    });
  }

  container.querySelector("#cs-reset-prog").addEventListener("click", () => {
    statuses = {};
    saveStatuses();
    st.steps.forEach((_, i) => syncStepVisual(i));
    updateProgress();
    applyFilters();
  });

  function stepMatchesFilters(idx) {
    const tagOk = activeTag === "all" || st.steps[idx].tag === activeTag;
    if (!tagOk) return false;
    const s = statuses[idx] || null;
    if (activeStatusFilter === "all") return true;
    if (activeStatusFilter === "unreviewed") return s === null;
    return s === activeStatusFilter;
  }

  function visibleIndices() {
    return st.steps.map((_, i) => i).filter(stepMatchesFilters);
  }

  function applyFilters() {
    pillEls.forEach((el, k) => el.classList.toggle("active", k === activeTag));
    statusPillEls.forEach((el, k) => el.classList.toggle("active", k === activeStatusFilter));
    stepCards.forEach((el, idx) => {
      el.style.display = stepMatchesFilters(idx) ? "" : "none";
    });
    const vis = visibleIndices();
    if (vis.length && !vis.includes(activeIdx)) {
      pick(vis[0], { scrollStep: false, scrollCode: true });
    } else {
      requestAnimationFrame(drawConnector);
    }
  }

  // Draw sleek SVG cubic Bezier curve from active step card to active code lines
  function drawConnector() {
    connSvg.innerHTML = "";
    const card = stepCards[activeIdx];
    const step = st.steps[activeIdx];
    if (!card || !step || card.style.display === "none") return;

    const firstLn = step.lines[0] && step.lines[0][0];
    const lastPair = step.lines[step.lines.length - 1];
    const lastLn = lastPair && lastPair[1];
    const firstRow = lineEls.get(firstLn);
    const lastRow = lineEls.get(lastLn) || firstRow;
    if (!firstRow || !lastRow) return;

    const stageRect = stageEl.getBoundingClientRect();
    const cardRect = card.getBoundingClientRect();
    const codeRect = codeEl.getBoundingClientRect();
    const r1 = firstRow.getBoundingClientRect();
    const r2 = lastRow.getBoundingClientRect();

    // Only draw if target lines are at least partially inside the visible code viewport
    if (r2.bottom < codeRect.top || r1.top > codeRect.bottom) return;

    const x1 = cardRect.right - stageRect.left;
    const y1 = (cardRect.top + Math.min(cardRect.height, 74) / 2) - stageRect.top;
    const x2 = codeRect.left - stageRect.left;
    const clampTop = Math.max(r1.top, codeRect.top);
    const clampBot = Math.min(r2.bottom, codeRect.bottom);
    const y2 = ((clampTop + clampBot) / 2) - stageRect.top;
    const dx = Math.max(24, (x2 - x1) * 0.55);

    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`);
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", "var(--hi-border)");
    path.setAttribute("stroke-width", "2");
    path.setAttribute("stroke-opacity", "0.75");

    const dot1 = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    dot1.setAttribute("cx", String(x1));
    dot1.setAttribute("cy", String(y1));
    dot1.setAttribute("r", "3.5");
    dot1.setAttribute("fill", "var(--hi-border)");

    const dot2 = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    dot2.setAttribute("cx", String(x2));
    dot2.setAttribute("cy", String(y2));
    dot2.setAttribute("r", "3.5");
    dot2.setAttribute("fill", "var(--hi-border)");

    connSvg.append(path, dot1, dot2);
  }

  codeEl.addEventListener("scroll", () => requestAnimationFrame(drawConnector));
  window.addEventListener("scroll", () => requestAnimationFrame(drawConnector), { passive: true });
  window.addEventListener("resize", () => requestAnimationFrame(drawConnector));

  function pick(idx, opts = { scrollStep: false, scrollCode: true }) {
    if (!st.steps[idx]) return;
    activeIdx = idx;
    stepCards.forEach((el, j) => el.classList.toggle("on", j === idx));
    if (opts.scrollStep && stepCards[idx]) {
      stepCards[idx].scrollIntoView({ block: "nearest", behavior: "smooth" });
    }
    const step = st.steps[idx];
    const onLines = new Set();
    step.lines.forEach(([a, b]) => { for (let k = a; k <= b; k++) onLines.add(k); });
    rangeBadgeEl.textContent = step.lines.map(([a, b]) => (a === b ? `Line ${a}` : `Lines ${a}–${b}`)).join(", ");

    let firstEl = null;
    lineEls.forEach((el, ln) => {
      const hit = onLines.has(ln);
      el.classList.toggle("on", hit);
      if (hit && !firstEl) firstEl = el;
    });
    if (opts.scrollCode && firstEl) {
      firstEl.scrollIntoView({ block: "center", behavior: "smooth" });
    }
    setTimeout(drawConnector, 160);
    requestAnimationFrame(drawConnector);
  }

  // Initialize visuals & progress
  st.steps.forEach((_, i) => syncStepVisual(i));
  updateProgress();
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
          setTimeout(() => row.classList.remove("flash"), 950);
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
      pick(vis[(pos + 1) % vis.length], { scrollStep: true, scrollCode: true });
    },
    prev() {
      const vis = visibleIndices();
      if (!vis.length) return;
      const pos = vis.indexOf(activeIdx);
      pick(vis[(pos - 1 + vis.length) % vis.length], { scrollStep: true, scrollCode: true });
    },
    markGotIt() {
      const next = statuses[activeIdx] === "understood" ? null : "understood";
      setStepStatus(activeIdx, next);
      if (next === "understood") {
        const vis = visibleIndices();
        const pos = vis.indexOf(activeIdx);
        if (pos !== -1 && pos + 1 < vis.length) {
          pick(vis[pos + 1], { scrollStep: true, scrollCode: true });
        }
      }
    },
    markConfusedAndAsk() {
      const ref = stepRefs[activeIdx];
      if (!ref) return;
      setStepStatus(activeIdx, "confused");
      ref.drawer.classList.add("open");
      ref.askBtn.classList.add("ask-on");
      ref.input.focus();
      requestAnimationFrame(drawConnector);
    },
    toggleFocus,
    resetFilter() {
      activeTag = "all";
      activeStatusFilter = "all";
      applyFilters();
    },
    getStatuses() { return Object.assign({}, statuses); },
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
{_FONT_LINKS}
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
  await navigator.clipboard.writeText(storyToMarkdown(DATA, ctrl.getStatuses()));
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
  else if (e.key === "g") {{ e.preventDefault(); ctrl.markGotIt(); }}
  else if (e.key === "c") {{ e.preventDefault(); ctrl.markConfusedAndAsk(); }}
  else if (e.key === "f") {{ e.preventDefault(); ctrl.toggleFocus(); }}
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
  grid-template-columns: 280px minmax(0, 1fr);
  min-height: calc(100vh - 56px);
}
@media (max-width: 980px) { .explorer-layout { grid-template-columns: 1fr; } }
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
  border-radius: 8px;
  background: var(--bg);
  font-size: 13px;
}
.search-input:focus { outline: 2px solid var(--accent-ring); border-color: var(--accent); }
.lang-pills { display: flex; flex-wrap: wrap; gap: 4px; max-height: 76px; overflow-y: auto; }
.lang-pill {
  font-size: 11px;
  font-weight: 500;
  padding: 2px 8px;
  border-radius: 999px;
  border: 1px solid var(--line);
  background: var(--panel-alt);
  color: var(--mute);
  cursor: pointer;
}
.lang-pill.active { background: var(--accent-soft); border-color: var(--accent); color: var(--accent); font-weight: 600; }
.file-list { overflow-y: auto; flex: 1; padding: 6px; }
.file-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
  text-align: left;
  padding: 7.5px 10px;
  border: 1px solid transparent;
  border-radius: 8px;
  background: transparent;
  cursor: pointer;
  font-size: 13px;
}
.file-item:hover { background: var(--panel-alt); }
.file-item.active { background: var(--accent-soft); border-color: var(--accent); font-weight: 600; }
.file-path { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file-meta { font: 11px var(--font-mono); color: var(--mute); white-space: nowrap; }
.model-input {
  padding: 4.5px 9px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--bg);
  font: 12px var(--font-mono);
  width: 220px;
}
.endpoint-bar {
  display: none;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 9px 22px;
  background: var(--panel-alt);
  border-bottom: 1px solid var(--line);
  font-size: 12.5px;
}
.endpoint-bar.open { display: flex; }
.endpoint-bar input {
  padding: 4.5px 9px;
  border: 1px solid var(--line);
  border-radius: 7px;
  background: var(--panel);
  font: 12px var(--font-mono);
  width: 245px;
}
.endpoint-note { color: var(--mute); font-size: 12px; }
.chk-label { display: inline-flex; align-items: center; gap: 5px; font-size: 12.5px; color: var(--mute); cursor: pointer; }
"""

    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{root_esc} — CodeStory Explorer</title>
{_FONT_LINKS}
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
  <span class="endpoint-note">Leave blank to use .env / provider credentials. Sent via header, never saved to disk.</span>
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
    currentCtrl = mountStory(mountEl, data, {{
      getFile: () => currentFile,
      getModel: () => modelEl.value.trim(),
      getApiBase: () => baseEl.value.trim(),
      getOffline: () => offlineEl.checked,
      getHeaders: requestHeaders,
    }});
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
  await navigator.clipboard.writeText(storyToMarkdown(currentData, currentCtrl ? currentCtrl.getStatuses() : null));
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
  else if (e.key === "g" && currentCtrl) {{ e.preventDefault(); currentCtrl.markGotIt(); }}
  else if (e.key === "c" && currentCtrl) {{ e.preventDefault(); currentCtrl.markConfusedAndAsk(); }}
  else if (e.key === "f" && currentCtrl) {{ e.preventDefault(); currentCtrl.toggleFocus(); }}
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
