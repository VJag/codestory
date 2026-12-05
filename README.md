# CodeStory

**Turn any source file — in any programming language — into an interactive, verified plain-English story view, served directly from memory.**

Instead of reading unfamiliar code line-by-line from top to bottom, CodeStory pairs **plain-English intent on the left** with **syntax-highlighted source code on the right**, links every step bidirectionally to its exact line numbers, and **deterministically verifies** that the explanation isn't hiding side effects or skipping logic.

> Nothing is written to disk unless you ask for it (`-o` or the **Download HTML** button).

---

## Why CodeStory?

When you open an unfamiliar file (Go, Rust, TypeScript, Python, Java, SQL, Terraform…), raw code hides *why* blocks exist, while normal LLM chat summaries drift from exact lines or silently gloss over database writes and edge cases.

CodeStory solves both:
1. **Mental-model order** — explains code in the order a reader should understand it, tagged by role (`check`, `math`, `rule`, `changes data`, `glue`).
2. **Deterministic verification** — scans the real source lines (ignoring comments) to catch mislabeled side effects and highlight uncovered meaningful lines.
3. **Zero file clutter** — serves single files or an entire **Repo Explorer** directly from RAM on `127.0.0.1`.
4. **Any language, any LLM** — 35+ languages built in (with automatic fallback for any text file) and any provider supported by [LiteLLM](https://docs.litellm.ai/) (Gemini, Claude, OpenAI, OpenRouter, local Ollama) plus a **zero-API `--offline` mode**.

---

## How It Works (5-Stage Pipeline)

```text
  Source File / Stdin / Repo
              │
              ▼
  ┌────────────────────────────────────────────────────────┐
  │ 1. Detect & Prepare  (languages.py)                    │
  │    Detect language (35+ built-in + generic fallback),  │
  │    number lines 1..N, slice (--lines) or chunk large   │
  │    files cleanly along blank-line boundaries.          │
  └──────────────────────────┬─────────────────────────────┘
                             ▼
  ┌────────────────────────────────────────────────────────┐
  │ 2. Explain  (analyzer.py)                              │
  │    Ask any LLM via LiteLLM for structured JSON:        │
  │    summary, ordered steps, semantic tags, line ranges, │
  │    doubts, and a concrete example_run trace.           │
  │    (--offline uses language heuristics with zero API.) │
  └──────────────────────────┬─────────────────────────────┘
                             ▼
  ┌────────────────────────────────────────────────────────┐
  │ 3. Validate  (verify.py)                               │
  │    Clamp & merge line ranges to real file bounds,      │
  │    whitelist tags, drop malformed entries.             │
  └──────────────────────────┬─────────────────────────────┘
                             ▼
  ┌────────────────────────────────────────────────────────┐
  │ 4. Deterministically Verify  (verify.py)               │
  │    Strip comments, scan actual code for side effects   │
  │    (DB, disk, network, logging, state mutation).       │
  │    Flag tag/side-effect mismatches & compute exact     │
  │    coverage % of meaningful lines.                     │
  └──────────────────────────┬─────────────────────────────┘
                             ▼
  ┌────────────────────────────────────────────────────────┐
  │ 5. Render & Serve in Memory  (render.py + server.py)   │
  │    Self-contained interactive HTML served from RAM:    │
  │    • Bidirectional click (step ↔ code line)            │
  │    • Offline client-side syntax highlighting           │
  │    • Tag filters, keyboard nav (j/k), dark/light mode  │
  │    • Repo Explorer with mtime-aware in-memory cache    │
  └────────────────────────────────────────────────────────┘
```

### Semantic Tags

| Tag | Meaning |
|-----|---------|
| `check` | Validation, preconditions, permissions, or guard clauses |
| `math` | Pure calculation, parsing, or data transformation (no I/O) |
| `rule` | Business rules, branching policy, or routing decisions |
| `changes data` | Writes to DB, disk, network, stdout/logging, or shared state |
| `glue` | Wiring, initialization, structs/types, config, or plumbing |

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

### 2. Configure a Model Key (Optional — skip for `--offline`)

Copy `.env.example` to `.env` (or place it at `~/.config/codestory/.env` to use `codestory` from any repo):

```bash
cp .env.example .env
# Edit .env and set GEMINI_API_KEY=... (or ANTHROPIC_API_KEY / OPENAI_API_KEY / Ollama)
```

Default model: **`gemini/gemini-3.5-flash-lite`** (fast & inexpensive).

### 3. Run

```bash
# Interactive Repo Explorer for ANY codebase (serves in memory, opens browser)
uv run codestory .
uv run codestory /path/to/any/project

# Try the bundled polyglot examples (Go, TypeScript, Rust, SQL)
uv run codestory examples

# Single file (any language) — opens in-memory Story View
uv run codestory examples/checkout.go
uv run codestory examples/rate_limiter.ts
uv run codestory examples/retry.rs
uv run codestory examples/monthly_revenue.sql

# Focus on a specific function / line slice (preserves real line numbers)
uv run codestory path/to/large_file.java --lines 120:260

# Zero-API offline mode (structural blocks + heuristic tags)
uv run codestory examples/checkout.go --offline

# Pipe from stdin (e.g., git show, curl, clipboard)
git show HEAD~1:src/app.py | uv run codestory - --lang python

# Output verified JSON for scripts or CI
uv run codestory examples/checkout.go --json

# Optionally save a standalone HTML file
uv run codestory examples/checkout.go -o checkout.story.html --no-open
```

---

## Works on Any Language

CodeStory ships with dedicated language specs (detection, comment stripping, boilerplate filtering, side-effect patterns, and offline syntax highlighting) for **35+ languages**:

- **Backend & Systems:** Go, Rust, Python, Java, Kotlin, C, C++, C#, Scala, Elixir, Ruby, PHP, Swift, Lua, Dart
- **Web:** TypeScript, TSX, JavaScript, JSX, HTML, CSS/SCSS
- **Data, Infra & Config:** SQL, Shell (`bash`/`zsh`/`sh`), Dockerfile, Terraform/HCL, YAML, TOML, JSON, Makefile

**Any other language or file extension** still works seamlessly via shebang detection, `--lang <name>`, and a universal fallback analyzer.

---

## Works with Any Model, Any Key, Any Endpoint (Future-Proof)

CodeStory has **no hardcoded provider allowlist**. Everything routes cleanly through [LiteLLM](https://docs.litellm.ai/docs/providers) with `drop_params=True`, so any model released today or in the future works with zero code changes.

### 1. Universal flags & environment variables

```bash
# Any LiteLLM provider/model + universal key
uv run codestory app.py --model anthropic/claude-sonnet-4-5 --api-key sk-ant-...
uv run codestory app.py --model openai/gpt-5 --api-key sk-...
uv run codestory app.py --model gemini/gemini-3.5-flash-lite --api-key AIza...

# Any custom OpenAI-compatible server (vLLM, LM Studio, LiteLLM Proxy, internal gateway)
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

Or set once in `.env` (or `~/.config/codestory/.env`):

```bash
CODESTORY_MODEL=provider/any-future-model
CODESTORY_API_KEY=...
CODESTORY_API_BASE=https://...      # optional
CODESTORY_API_VERSION=...           # optional
CODESTORY_EXTRA_HEADERS='{"X-Custom":"value"}'  # optional
```

> **Auto-detection:** If you don't set `CODESTORY_MODEL`, CodeStory automatically detects whichever standard key is in your environment (`GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `OPENROUTER_API_KEY`, `DEEPSEEK_API_KEY`, `XAI_API_KEY`, `GROQ_API_KEY`, `MISTRAL_API_KEY`).

### 2. Optional config file (`.codestory.toml` or `~/.config/codestory/config.toml`)

```toml
model = "my-future-model"
api_base = "https://llm.internal.company/v1"
temperature = 0.2
max_tokens = 4096

[extra_headers]
X-Team = "platform"
```

### 3. Live switching in the Repo Explorer

Click **Key / Base** in the Repo Explorer toolbar to switch models, custom `api_base` URLs, or a session-only API key on the fly (sent via the `X-CodeStory-API-Key` header — never placed in URLs or written to disk).

---

## Interactive Controls & Comprehension Mode

- **Editorial Typography & Nice Lines:** Uses **Plus Jakarta Sans** + **JetBrains Mono** (with offline system fallbacks), color-coded semantic gutter rails on every code line, an active **SVG curved Bezier connector** linking each step to its exact code lines, **Focus dimming**, **Wrap**, **A- / A+** font sizing, and one-click **Copy lines**.
- **Mark Understanding (`✓ Got it` / `? Needs clarity`):** Track which parts of a file you understand with a live **Understanding Progress Bar** (saved per file in `localStorage`) and filter by `All`, `Unreviewed`, `Needs clarity`, or `Got it`.
- **Ask for More Explanation:** Click **`? Needs clarity`** or **`Ask deeper`** on any step to open an inline tutor with 1-click presets (`Explain simply`, `Line-by-line`, `Concrete example`, `Edge cases`) or ask your own follow-up question live via `POST /api/explain` (works in both single-file and Repo Explorer modes!).

| Action | Shortcut / UI |
|--------|---------------|
| Next / previous step | `j` / `k` or `↓` / `↑` |
| Mark current step **Got it** & advance | `g` |
| Mark **Needs clarity** & open **Ask deeper** | `c` |
| Toggle **Focus dimming** on code pane | `f` |
| Jump from code line → explaining step | Click any line in the code pane |
| Jump to uncovered line | Click any `L<n>` chip in **Uncovered meaningful lines** |
| Filter steps by comprehension or tag | Click status or tag pills |
| Reset filters | `Esc` |
| Focus file search (Explorer mode) | `/` |
| Toggle dark / light theme | `t` or **Theme** button |
| Export walkthrough | **Copy Markdown** (includes Got it / Needs clarity marks) or **Download HTML** |

---

## Project Layout

```text
codestory/
├── src/codestory/
│   ├── config.py      # Provider-agnostic LLM config (CLI, env, .codestory.toml, auto-detect)
│   ├── languages.py   # 35+ language specs, comment stripping, side-effect rules, repo walker
│   ├── analyzer.py    # Multi-provider LiteLLM client, large-file chunking, JSON repair, offline mode
│   ├── verify.py      # Deterministic range clamping, side-effect audit, coverage metrics
│   ├── render.py      # Self-contained HTML Story View & Repo Explorer SPA (zero CDN)
│   ├── server.py      # Threading in-memory HTTP server + mtime-aware cache
│   └── cli.py         # `codestory` CLI entrypoint
├── examples/          # Sample Go, TypeScript, Rust, and SQL files
├── tests/             # Unit & integration test suite
└── pyproject.toml
```

---

## Development & Tests

```bash
uv sync --extra dev
uv run pytest -q
```

---

## License

MIT — see [LICENSE](LICENSE).
