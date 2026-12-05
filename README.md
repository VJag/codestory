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

## Switching Models (Any Provider via LiteLLM)

Pass `--model` or set `CODESTORY_MODEL`:

```bash
# Google Gemini (default)
uv run codestory app.py --model gemini/gemini-3.5-flash-lite
uv run codestory app.py --model gemini/gemini-2.5-flash

# Anthropic Claude
uv run codestory app.py --model anthropic/claude-sonnet-4-5

# OpenAI
uv run codestory app.py --model openai/gpt-4o-mini

# Local & private via Ollama (no API key required)
uv run codestory app.py --model ollama/qwen2.5-coder:7b
```

---

## Interactive Controls

| Action | Shortcut / UI |
|--------|---------------|
| Next / previous step | `j` / `k` or `↓` / `↑` |
| Jump from code line → explaining step | Click any line in the code pane |
| Jump to uncovered line | Click any `L<n>` chip in **Uncovered meaningful lines** |
| Filter steps by tag | Click tag pills (`check`, `math`, `rule`, `changes data`, `glue`) |
| Reset filter | `Esc` |
| Focus file search (Explorer mode) | `/` |
| Toggle dark / light theme | `t` or **Theme** button |
| Export walkthrough | **Copy Markdown** or **Download HTML** (in-browser, no server writes) |

---

## Project Layout

```text
codestory/
├── src/codestory/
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
