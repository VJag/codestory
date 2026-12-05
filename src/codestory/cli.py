"""Command-line interface for CodeStory.

Examples:
    codestory path/to/file.go               # single file, in-memory browser view
    codestory .                             # interactive Repo Explorer (any language)
    codestory app.ts --lines 40:140         # focus on one function/range
    codestory main.rs --offline             # zero-API structural story
    codestory main.py --model ollama/qwen2.5-coder:7b
    cat script.sh | codestory - --lang bash # explain stdin
    codestory file.java --json              # machine-readable verified JSON
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from codestory.analyzer import build_story, load_env_files
from codestory.render import render_story_html
from codestory.server import serve_directory, serve_single


def _parse_lines(spec: str | None) -> tuple[int | None, int | None]:
    if not spec:
        return None, None
    cleaned = spec.strip()
    if ":" in cleaned:
        left, right = cleaned.split(":", 1)
    elif "-" in cleaned:
        left, right = cleaned.split("-", 1)
    else:
        raise ValueError(f"Expected START:END for --lines, got '{spec}'")
    start = int(left) if left.strip() else None
    end = int(right) if right.strip() else None
    return start, end


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="codestory",
        description="Turn any source file or repo (any language) into a verified, interactive plain-English story view — served in memory.",
    )
    ap.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Source file, directory (launches Repo Explorer), or '-' for stdin (default: current directory)",
    )
    ap.add_argument("--model", help="LiteLLM model (e.g. gemini/gemini-3.5-flash-lite, anthropic/claude-sonnet-4-5, openai/gpt-4o-mini, ollama/qwen2.5-coder:7b)")
    ap.add_argument("--offline", action="store_true", help="Zero-API structural & heuristic mode")
    ap.add_argument("--lang", help="Override language detection (e.g. rust, go, sql, typescript)")
    ap.add_argument("--lines", help="Explain a 1-based line range, e.g. 40:140")
    ap.add_argument("--port", type=int, default=0, help="Local HTTP port (0 = auto-pick)")
    ap.add_argument("--no-open", action="store_true", help="Do not automatically open the browser")
    ap.add_argument("-o", "--out", type=Path, help="Optionally save standalone HTML to disk (single-file mode)")
    ap.add_argument("--json", dest="as_json", action="store_true", help="Print verified story JSON to stdout and exit")
    return ap


def main(argv: list[str] | None = None) -> int:
    ap = build_parser()
    args = ap.parse_args(argv)

    # Read from stdin
    if args.target == "-":
        load_env_files()
        source = sys.stdin.read()
        if not source.strip():
            print("No input received on stdin.", file=sys.stderr)
            return 1
        try:
            start_ln, end_ln = _parse_lines(args.lines)
            result = build_story(
                source,
                title="stdin",
                lang_override=args.lang,
                model_override=args.model,
                offline=args.offline,
                start_line=start_ln,
                end_line=end_ln,
            )
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        return _finish_single(result, args)

    target = Path(args.target)
    if not target.exists():
        print(f"Not found: {target}", file=sys.stderr)
        return 1

    load_env_files(target)

    # Directory -> in-memory Repo Explorer
    if target.is_dir():
        if args.as_json or args.out:
            print("--json and --out apply to single files, not directories.", file=sys.stderr)
            return 2
        serve_directory(
            target,
            default_model=args.model,
            default_offline=args.offline,
            port=args.port,
            open_browser=not args.no_open,
        )
        return 0

    # Single file
    try:
        start_ln, end_ln = _parse_lines(args.lines)
        source = target.read_text(encoding="utf-8", errors="replace")
        result = build_story(
            source,
            title=target.name,
            path=target,
            lang_override=args.lang,
            model_override=args.model,
            offline=args.offline,
            start_line=start_ln,
            end_line=end_ln,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return _finish_single(result, args)


def _finish_single(result, args: argparse.Namespace) -> int:
    if args.as_json:
        print(json.dumps(result.to_payload(), indent=2))
        return 0

    stats = result.story.get("stats") or {}
    print(
        f"{result.title} [{result.language.name}] — "
        f"{stats.get('step_count', 0)} steps, "
        f"{stats.get('coverage_pct', 100)}% covered, "
        f"{len(result.story.get('uncovered', []))} uncovered "
        f"({result.elapsed_ms}ms)",
        flush=True,
    )

    html = render_story_html(result)
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(html, encoding="utf-8")
        print(f"Saved HTML to {args.out}", flush=True)
        if args.no_open:
            return 0

    serve_single(html, port=args.port, open_browser=not args.no_open)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
