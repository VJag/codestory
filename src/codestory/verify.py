"""Deterministic validation and verification for generated code stories.

Catches LLM hallucinations before rendering:
- Clamps line ranges to the actual file bounds.
- Whitelists semantic tags.
- Audits side effects against actual non-comment code lines.
- Reports uncovered meaningful lines and coverage percentage.
"""

from __future__ import annotations

from codestory.languages import LanguageSpec

TAGS: tuple[str, ...] = ("check", "math", "rule", "changes data", "glue")


def validate(story: dict, n_lines: int, *, line_offset: int = 0) -> dict:
    """Sanitize and normalize raw story JSON to guarantee safe structure."""
    min_ln = 1 + line_offset
    max_ln = n_lines + line_offset

    clean_steps: list[dict] = []
    for raw in story.get("steps", []):
        if not isinstance(raw, dict):
            continue
        text = raw.get("text")
        if not isinstance(text, str) or not text.strip():
            continue

        ranges: list[list[int]] = []
        for r in raw.get("lines", []):
            if isinstance(r, int):
                a, b = r, r
            else:
                try:
                    a, b = int(r[0]), int(r[1])
                except (TypeError, ValueError, IndexError):
                    continue
            lo, hi = min(a, b), max(a, b)
            lo = max(min_ln, lo)
            hi = min(max_ln, hi)
            if lo <= hi:
                ranges.append([lo, hi])

        if not ranges:
            continue

        # Merge adjacent/overlapping ranges within a step
        ranges.sort()
        merged: list[list[int]] = [ranges[0]]
        for a, b in ranges[1:]:
            if a <= merged[-1][1] + 1:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])

        raw_tag = str(raw.get("tag", "")).strip().lower()
        tag = raw_tag if raw_tag in TAGS else "glue"
        doubt = str(raw.get("doubt") or "").strip()

        clean_steps.append(
            {
                "text": text.strip(),
                "tag": tag,
                "lines": merged,
                "doubt": doubt,
                "flags": [],
            }
        )

    example_run = [str(x).strip() for x in story.get("example_run", []) if str(x).strip()][:8]
    summary = str(story.get("summary") or "").strip()

    return {
        "summary": summary,
        "steps": clean_steps,
        "example_run": example_run,
        "uncovered": [],
        "stats": {},
    }


def _meaningful_line_numbers(lines: list[str], lang: LanguageSpec, *, line_offset: int = 0) -> list[int]:
    """Return 1-based line numbers that are meaningful (not blank, comment, or boilerplate)."""
    meaningful: list[int] = []
    in_block = False
    open_tok, close_tok = lang.block_comment if lang.block_comment else (None, None)

    for idx, line in enumerate(lines, start=1 + line_offset):
        stripped = line.strip()

        if in_block and close_tok:
            if close_tok in stripped:
                in_block = False
            continue

        if open_tok and close_tok and stripped.startswith(open_tok):
            # Single-line block comment or docstring
            rest = stripped[len(open_tok):]
            if close_tok not in rest:
                in_block = True
            continue

        if lang.is_boilerplate_line(stripped):
            continue

        meaningful.append(idx)
    return meaningful


def _strip_comments_for_scan(lines_slice: list[str], lang: LanguageSpec) -> str:
    """Strip single-line comments before scanning for side effects to cut false positives."""
    return "\n".join(lang.strip_line_comment(ln) for ln in lines_slice)


def verify(story: dict, lines: list[str], lang: LanguageSpec, *, line_offset: int = 0) -> dict:
    """Deterministically verify step tags against side effects and measure line coverage."""
    side_re = lang.side_effect_re
    covered: set[int] = set()
    warning_count = 0

    for step in story["steps"]:
        step_code_lines: list[str] = []
        for a, b in step["lines"]:
            covered.update(range(a, b + 1))
            start_idx = max(0, a - 1 - line_offset)
            end_idx = min(len(lines), b - line_offset)
            step_code_lines.extend(lines[start_idx:end_idx])

        scannable = _strip_comments_for_scan(step_code_lines, lang)
        touches = bool(side_re.search(scannable))

        if touches and step["tag"] != "changes data":
            step["flags"].append("Looks like it may have side effects (I/O, state, or logging) — double-check tag.")
            warning_count += 1
        elif step["tag"] == "changes data" and not touches:
            step["flags"].append("Tagged 'changes data', but no obvious write/I/O call was found here.")
            warning_count += 1

    meaningful = _meaningful_line_numbers(lines, lang, line_offset=line_offset)
    uncovered = [ln for ln in meaningful if ln not in covered]
    covered_meaningful = len(meaningful) - len(uncovered)
    coverage_pct = round((covered_meaningful / len(meaningful)) * 100) if meaningful else 100

    story["uncovered"] = uncovered
    story["stats"] = {
        "total_lines": len(lines),
        "meaningful_lines": len(meaningful),
        "covered_lines": covered_meaningful,
        "coverage_pct": coverage_pct,
        "step_count": len(story["steps"]),
        "warning_count": warning_count,
        "line_offset": line_offset,
    }
    return story
