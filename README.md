<div align="center">

# CodeStory

**Turn any source file — in any programming language — into an interactive, verified plain-English story view, served directly from memory.**

[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776ab?logo=python&logoColor=white)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-22c55e.svg)](LICENSE)
[![Languages: 35+](https://img.shields.io/badge/languages-35%2B%20%26%20any%20text-8b5cf6)](#works-on-any-language)
[![Any LLM via LiteLLM](https://img.shields.io/badge/LLM-any%20model%20%2F%20key%20%2F%20endpoint-2563eb)](#works-with-any-model-any-key-any-endpoint)
[![Offline Mode](https://img.shields.io/badge/offline-supported-64748b)](#quick-start)

<br />

<img src="docs/images/hero-story-light.png" alt="CodeStory light view showing plain-English steps linked by a curved SVG connector to highlighted Go code lines" width="100%" />

*Plain-English intent on the left, syntax-highlighted code on the right, linked bidirectionally by exact line numbers — with deterministic verification and zero generated files cluttering your repo.*

</div>

---

## Why CodeStory?

Opening an unfamiliar codebase usually means choosing between two bad options: reading raw code line-by-line without knowing *why* blocks exist, or pasting files into an LLM chat that drifts from exact line numbers and quietly glosses over database writes and edge cases.

CodeStory gives you a third way:

- **Mental-model order** — walks you through code in the order a human should understand it, tagged by role (`check`, `math`, `rule`, `changes data`, `glue`).
- **Deterministic verification** — scans real non-comment code lines to flag mislabeled side effects (DB writes, disk I/O, network calls, logging) and reports exact coverage % of meaningful lines.
- **Active comprehension & inline tutor** — mark every step **`✓ Got it`** or **`? Needs clarity`**, track your progress bar, and ask follow-up questions (**`Ask deeper`**) right inside any confusing step.
- **Zero file clutter** — serves single files or a full **Repo Explorer** directly from RAM on `127.0.0.1` (nothing written to disk unless you pass `-o` or click **Download HTML**).
- **Any language, any model** — 35+ languages built in (plus fallback for any text file) and any current or future LLM via [LiteLLM](https://docs.litellm.ai/docs/providers) — plus a zero-API `--offline` mode.

---

## Visual Tour

### 1. Mark Understanding & Ask for Deeper Explanations (Dark Mode)

Track what you’ve understood (`✓ Got it`) vs. what’s unclear (`? Needs clarity`). Clicking **`? Needs clarity`** or **`Ask deeper`** opens an inline tutor right inside that step — with 1-click prompts (`Explain simply`, `Line-by-line`, `Concrete example`, `Edge cases`) or your own question grounded in those exact lines.

<img src="docs/images/ask-deeper-dark.png" alt="CodeStory dark mode showing Needs clarity filter, inline Ask deeper AI tutor answer with example and gotcha callout, and curved connector to highlighted lines 32-38" width="100%" />

### 2. In-Memory Polyglot Repo Explorer

Point `codestory` at **any directory** to browse Go, TypeScript, Rust, Python, Java, SQL, Terraform, Shell, and more in one unified sidebar — with language filter pills, instant search (`/`), `mtime`-aware RAM caching, and live model/endpoint switching.

<img src="docs/images/repo-explorer.png" alt="CodeStory Repo Explorer browsing Go, SQL, TypeScript, and Rust files in memory" width="100%" />

---

## How It Works (5-Stage Verified Pipeline)

```mermaid
flowchart LR
    A["1. Detect & Prepare<br/>(languages.py)"] --> B["2. Explain<br/>(analyzer.py)"]
    B --> C["3. Validate<br/>(verify.py)"]
    C --> D["4. Verify Side Effects<br/>& Coverage (verify.py)"]
    D --> E["5. Serve in Memory<br/>(render.py + server.py)"]
```

| Stage | Module | What Happens |
|-------|--------|--------------|
| **1. Detect & Prepare** | `languages.py` | Detects language (35+ built-in + shebang + generic fallback), numbers lines `1..N`, slices `--lines START:END`, or splits large files cleanly on blank-line boundaries. |
| **2. Explain** | `analyzer.py` | Calls any LLM via LiteLLM for structured JSON (`summary`, ordered `steps`, semantic `tag`, `lines`, `doubt`, and concrete `example_run`). `--offline` uses local heuristics with zero API calls. |
| **3. Validate** | `verify.py` | Clamps & merges line ranges to true file bounds, whitelists tags, drops malformed/hallucinated entries. |
| **4. Verify** | `verify.py` | Strips comments, scans real code for side effects (DB, disk, network, logging, state mutation), flags tag mismatches, and calculates meaningful-line coverage %. |
| **5. Render & Serve** | `render.py`, `server.py` | Serves an interactive UI from RAM with curved SVG connectors, colored gutter rails, focus dimming, comprehension tracking, and `POST /api/explain` for live follow-up Q&A. |

### Semantic Tags

| Tag | Gutter Color | Meaning |
|-----|--------------|---------|
| `check` | Amber | Validation, preconditions, permissions, or guard clauses |
| `math` | Emerald | Pure calculation, parsing, or data transformation (no I/O) |
| `rule` | Violet | Business rules, branching policy, or routing decisions |
| `changes data` | Rose | Writes to DB, disk, network, stdout/logging, or shared state |
| `glue` | Slate | Wiring, initialization, structs/types, config, or plumbing |

---

## Quick Start

### 1. Install

Using [`uv`](https://docs.astral.sh/uv/) (recommended):

```bash
git clone https://github.com/VJag/codestory.git
cd codestory
uv sync
```

Or with `pip`:

```bash
pip install -e .
```

### 2. Add Any API Key *(optional — skip for `--offline`)*

```bash
# Project-local OR global (~/.config/codestory/.env works from any repo!)
mkdir -p ~/.config/codestory
cp .env.example ~/.config/codestory/.env
# Edit and set GEMINI_API_KEY, OPENAI_API_KEY, ANTHROPIC_API_KEY, or CODESTORY_API_KEY
```

### 3. Run

```bash
# Try the bundled polyglot examples (Go, TypeScript, Rust, SQL)
uv run codestory examples

# Interactive Repo Explorer for ANY project on your machine
uv run codestory .
uv run codestory /path/to/any/repo

# Single file (any language) — opens in-memory Story View + live Ask deeper Q&A
uv run codestory examples/checkout.go
uv run codestory examples/rate_limiter.ts
uv run codestory examples/retry.rs
uv run codestory examples/monthly_revenue.sql

# Focus on a single function / line range (keeps true file line numbers)
uv run codestory path/to/large_file.java --lines 120:260

# Zero-API offline mode
uv run codestory examples/checkout.go --offline

# Pipe from stdin (git show, curl, clipboard)
git show HEAD~1:src/app.py | uv run codestory - --lang python

# Output verified JSON for scripts or CI
uv run codestory examples/checkout.go --json

# Optionally save a standalone HTML file
uv run codestory examples/checkout.go -o checkout.story.html --no-open
```

---

## Works on Any Language

Dedicated specs (detection, comment stripping, boilerplate filtering, side-effect rules, and offline syntax highlighting) for **35+ languages**:

- **Backend & Systems:** Go, Rust, Python, Java, Kotlin, C, C++, C#, Scala, Elixir, Ruby, PHP, Swift, Lua, Dart
- **Web:** TypeScript, TSX, JavaScript, JSX, HTML, CSS / SCSS / Less
- **Data, Infra & Config:** SQL, Shell (`bash`/`zsh`/`sh`), Dockerfile, Terraform / HCL, YAML, TOML, JSON, Makefile

Any other extension still works out of the box via shebang detection, `--lang <name>`, and a universal fallback analyzer.

---

## Works with Any Model, Any Key, Any Endpoint

CodeStory has **no hardcoded provider allowlist**. Requests pass through [LiteLLM](https://docs.litellm.ai/docs/providers) with `drop_params=True`, so any model released today or in the future works with zero code changes.

### Universal CLI Flags & Environment Variables

```bash
# Any provider/model + universal key
uv run codestory app.py --model gemini/gemini-3.5-flash-lite --api-key AIza...
uv run codestory app.py --model anthropic/claude-sonnet-4-5 --api-key sk-ant-...
uv run codestory app.py --model openai/gpt-5 --api-key sk-...

# Any OpenAI-compatible gateway (vLLM, LM Studio, LiteLLM Proxy, internal gateway)
uv run codestory app.py \
  --model my-future-model \
  --api-base https://llm.internal.company/v1 \
  --api-key my-gateway-token \
  --header "X-Team: platform"

# Local & private via Ollama (no API key needed)
uv run codestory app.py --model ollama/qwen2.5-coder:7b --api-base http://localhost:11434

# Cloud-native auth (AWS Bedrock IAM, Google Vertex ADC, Azure OpenAI)
uv run codestory app.py --model bedrock/anthropic.claude-3-7-sonnet-20250219-v1:0
uv run codestory app.py --model azure/my-deployment --api-base https://my.openai.azure.com --api-version 2024-10-21
```

Or configure once via `.env` / `~/.config/codestory/.env`:

```bash
CODESTORY_MODEL=provider/any-future-model
CODESTORY_API_KEY=...
CODESTORY_API_BASE=https://...                  # optional
CODESTORY_API_VERSION=...                       # optional
CODESTORY_EXTRA_HEADERS='{"X-Custom":"value"}'  # optional
```

> **Auto-detection:** If `CODESTORY_MODEL` is unset, CodeStory automatically picks a sensible default for whichever key is in your environment (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`, `XAI_API_KEY`, `GROQ_API_KEY`, `MISTRAL_API_KEY`).

### Optional Config File (`.codestory.toml` or `~/.config/codestory/config.toml`)

```toml
model = "my-future-model"
api_base = "https://llm.internal.company/v1"
temperature = 0.2
max_tokens = 4096

[extra_headers]
X-Team = "platform"
```

### Live Switching in the Browser

Click **`Key / Base`** in the Repo Explorer toolbar to switch models, custom `API Base` URLs, or a session-only `API Key` (sent via the `X-CodeStory-API-Key` header — never placed in URLs and never written to disk).

---

## Interactive Shortcuts & Controls

| Action | Shortcut / UI |
|--------|---------------|
| Next / previous step | `j` / `k` or `↓` / `↑` |
| Mark current step **Got it** & advance | `g` |
| Mark **Needs clarity** & open **Ask deeper** | `c` |
| Toggle **Focus dimming** on code pane | `f` |
| Jump from code line → explaining step | Click any line in the code pane |
| Jump to uncovered meaningful line | Click any `L<n>` chip below the story |
| Resize code font / wrap / copy snippet | `A-` / `A+` · `Wrap` · `Copy lines` |
| Filter steps by status or tag | Click comprehension or tag pills |
| Reset filters | `Esc` |
| Focus file search (Explorer mode) | `/` |
| Toggle dark / light theme | `t` or **Theme** button |
| Export walkthrough | **Copy Markdown** *(includes Got it / Needs clarity marks)* or **Download HTML** |

---

## Project Layout

```text
codestory/
├── src/codestory/
│   ├── config.py      # Provider-agnostic LLM config (CLI, env, .codestory.toml, auto-detect)
│   ├── languages.py   # 35+ language specs, comment stripping, side-effect rules, repo walker
│   ├── analyzer.py    # Multi-provider LiteLLM client, large-file chunking, follow-up tutor, offline mode
│   ├── verify.py      # Deterministic range clamping, side-effect audit, coverage metrics
│   ├── render.py      # Self-contained HTML Story View & Repo Explorer SPA
│   ├── server.py      # In-memory HTTP server, mtime-aware cache, POST /api/explain
│   └── cli.py         # `codestory` CLI entrypoint
├── docs/images/       # README screenshots
├── examples/          # Sample Go, TypeScript, Rust, and SQL files
├── tests/             # Unit & integration test suite
└── pyproject.toml
```

---

## Development & Tests

```bash
uv sync --extra dev
uv run pytest -v
```

---

## Roadmap

- Headless CLI runners (`--via cursor`, `--via claude`, `--via codex`, `--via gemini-cli`, `--via cmd`) to reuse existing coding-agent subscriptions without separate API keys
- `--from-json` + bundled Cursor / Claude Code `SKILL.md` for zero-config in-IDE stories
- Diff / PR story mode (`git diff | codestory --diff`)

---

## License

MIT — see [LICENSE](LICENSE).
