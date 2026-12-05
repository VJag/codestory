"""Command-line interface for CodeStory.

Works with any current or future LLM provider, API key, or OpenAI-compatible endpoint.

Examples:
    codestory path/to/file.go               # single file, in-memory browser view
    codestory .                             # interactive Repo Explorer (any language)
    codestory app.ts --lines 40:140         # focus on one function/range
    codestory main.rs --offline             # zero-API structural story
    codestory app.py --model anthropic/claude-sonnet-4-5 --api-key sk-ant-...
    codestory app.py --model my-local-model --api-base http://localhost:8000/v1
    cat script.sh | codestory - --lang bash # explain stdin
    codestory file.java --json              # machine-readable verified JSON
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from codestory.analyzer import build_story
from codestory.config import load_env_files, resolve_llm_config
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


def _parse_headers(items: list[str] | None) -> dict[str, str]:
    headers: dict[str, str] = {}
    for item in items or []:
        if ":" not in item:
            raise ValueError(f"Expected 'Key: Value' for --header, got '{item}'")
        k, v = item.split(":", 1)
        headers[k.strip()] = v.strip()
    return headers


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="codestory",
        description="Turn any source file or repo (any language, any model) into a verified, interactive plain-English story view — served in memory.",
    )
    ap.add_argument(
        "target",
        nargs="?",
        default=".",
        help="Source file, directory (launches Repo Explorer), or '-' for stdin (default: current directory)",
    )
    ap.add_argument("--model", help="Any LiteLLM model (e.g. gemini/gemini-3.5-flash-lite, anthropic/claude-sonnet-4-5, openai/gpt-5, ollama/qwen2.5-coder:7b, bedrock/..., azure/...)")
    ap.add_argument("--api-key", help="Universal API key override (or set CODESTORY_API_KEY / provider env var)")
    ap.add_argument("--api-base", help="Custom API base URL for any OpenAI-compatible gateway, Azure, vLLM, LM Studio, or Ollama")
    ap.add_argument("--api-version", help="Optional API version (e.g. for Azure OpenAI)")
    ap.add_argument("--header", action="append", metavar="KEY:VALUE", help="Extra HTTP header for enterprise gateways (repeatable)")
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

    try:
        headers = _parse_headers(args.header)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    # Read from stdin
    if args.target == "-":
        load_env_files()
        source = sys.stdin.read()
        if not source.strip():
            print("No input received on stdin.", file=sys.stderr)
            return 1
        try:
            start_ln, end_ln = _parse_lines(args.lines)
            cfg = resolve_llm_config(
                model=args.model,
                api_key=args.api_key,
                api_base=args.api_base,
                api_version=args.api_version,
                extra_headers=headers,
            )
            result = build_story(
                source,
                title="stdin",
                lang_override=args.lang,
                llm_config=cfg,
                offline=args.offline,
                start_line=start_ln,
                end_line=end_ln,
            )
        except Exception as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        return _finish_single(result, source, cfg, args)

    target = Path(args.target)
    if not target.exists():
        print(f"Not found: {target}", file=sys.stderr)
        return 1

    load_env_files(target)
    cfg = resolve_llm_config(
        model=args.model,
        api_key=args.api_key,
        api_base=args.api_base,
        api_version=args.api_version,
        extra_headers=headers,
        hint_path=target,
    )

    # Directory -> in-memory Repo Explorer
    if target.is_dir():
        if args.as_json or args.out:
            print("--json and --out apply to single files, not directories.", file=sys.stderr)
            return 2
        serve_directory(
            target,
            default_config=cfg,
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
            llm_config=cfg,
            offline=args.offline,
            start_line=start_ln,
            end_line=end_ln,
        )
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return _finish_single(result, source, cfg, args)


def _finish_single(result, source_text: str, cfg, args: argparse.Namespace) -> int:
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

    serve_single(
        html,
        result=result,
        source_text=source_text,
        llm_config=cfg,
        port=args.port,
        open_browser=not args.no_open,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
