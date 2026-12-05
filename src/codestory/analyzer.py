"""LLM & offline story analyzer — provider-agnostic via LiteLLM, supports any language and file size."""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path

from codestory.config import (
    DEFAULT_MODEL,
    LLMConfig,
    load_env_files,
    resolve_llm_config,
    resolve_model,
)
from codestory.languages import LanguageSpec, detect_language
from codestory.verify import validate, verify

CHUNK_THRESHOLD = 450
CHUNK_TARGET = 350

SYSTEM_PROMPT = """You explain source code to a competent developer who did not write it.
Return ONLY a valid JSON object, with no prose and no markdown fences:

{
  "summary": "one concise sentence: what this file is for",
  "steps": [
    {
      "text": "plain-English sentence explaining WHY this part exists (not syntax)",
      "tag": "check | math | rule | changes data | glue",
      "lines": [[start, end]],
      "doubt": "optional: what looks like a guess, magic number, or unhandled case"
    }
  ],
  "example_run": ["input: ...", "step 1: ...", "step 2: ...", "result: ..."]
}

Rules:
- Line numbers refer to the exact 1-based numbered listing you receive (inclusive).
- Order steps for reader comprehension (mental model first, not necessarily top-to-bottom).
- Cover every meaningful line. Blank lines, comments, braces, and simple imports may be skipped.
- Tag definitions:
  - "check": validation, precondition, permission check, or guard clause
  - "math": pure calculation, parsing, or data transformation with no I/O
  - "rule": business decision, branching policy, or routing logic
  - "changes data": writes to DB, disk, network, stdout/logging, or mutates shared/external state
  - "glue": wiring, initialization, types/structs, configuration, or plumbing
- Use domain words from the code. Keep each step text under 22 words.
- example_run: 3-6 short concrete strings tracing realistic sample values through the main path.
- Set "doubt" ONLY when something is genuinely ambiguous (magic number, unclear invariant, missing error case)."""


@dataclass
class StoryResult:
    title: str
    path: str
    language: LanguageSpec
    lines: list[str]
    story: dict
    model: str
    offline: bool
    elapsed_ms: int
    line_offset: int = 0
    api_base: str | None = None

    def to_payload(self) -> dict:
        meta = {
            "model": "offline" if self.offline else self.model,
            "offline": self.offline,
            "elapsed_ms": self.elapsed_ms,
        }
        if self.api_base and not self.offline:
            meta["api_base"] = self.api_base
        return {
            "title": self.title,
            "path": self.path,
            "language": self.language.to_client_dict(),
            "lines": self.lines,
            "line_offset": self.line_offset,
            "story": self.story,
            "meta": meta,
        }


def number_lines(lines: list[str], *, start_line: int = 1) -> str:
    return "\n".join(f"{i:>4}| {line}" for i, line in enumerate(lines, start=start_line))


def _extract_json(raw_text: str) -> dict:
    """Extract a JSON object from LLM output, tolerating code fences or stray prose."""
    text = raw_text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.MULTILINE).strip()
    try:
        data = json.loads(text)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass

    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start : end + 1]
        data = json.loads(candidate)
        if isinstance(data, dict):
            return data

    raise json.JSONDecodeError("Could not parse JSON object from model output", text, 0)


def _format_llm_error(exc: Exception, cfg: LLMConfig) -> RuntimeError:
    """Wrap provider/auth errors with a clear, provider-agnostic hint."""
    name = type(exc).__name__
    msg = str(exc)
    if "AuthenticationError" in name or "api_key" in msg.lower() or "api key" in msg.lower():
        return RuntimeError(
            f"Authentication failed for model '{cfg.model}': {msg}\n"
            "Tip: set CODESTORY_API_KEY (or your provider's key like GEMINI_API_KEY / OPENAI_API_KEY / "
            "ANTHROPIC_API_KEY), pass --api-key / --api-base, or use --offline."
        )
    return RuntimeError(f"LLM call failed for '{cfg.model}' ({name}): {msg}")


def _call_llm(
    title: str,
    lines: list[str],
    lang: LanguageSpec,
    *,
    cfg: LLMConfig,
    start_line: int = 1,
    chunk_note: str = "",
) -> dict:
    import litellm

    # Future-proof: automatically drop unsupported params (e.g. temperature on reasoning models)
    litellm.drop_params = True

    header = f"File: {title} (Language: {lang.name})"
    if chunk_note:
        header += f" — {chunk_note}"
    user_msg = f"{header}\n\n{number_lines(lines, start_line=start_line)}"

    kwargs = cfg.to_completion_kwargs()
    kwargs["messages"] = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_msg},
    ]

    last_err: Exception | None = None
    for attempt in range(2):
        try:
            resp = litellm.completion(**kwargs)
        except Exception as exc:
            raise _format_llm_error(exc, cfg) from exc

        content = resp.choices[0].message.content
        if isinstance(content, list):
            raw = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in content
            ).strip()
        else:
            raw = (content or "").strip()

        try:
            return _extract_json(raw)
        except json.JSONDecodeError as exc:
            last_err = exc
            if attempt == 0:
                kwargs["messages"] = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg + "\n\nIMPORTANT: Return ONLY strict valid JSON."},
                ]
    raise RuntimeError(f"Model '{cfg.model}' returned invalid JSON twice: {last_err}") from last_err


def _split_chunks(lines: list[str], *, start_line: int = 1, target: int = CHUNK_TARGET) -> list[tuple[int, list[str]]]:
    """Split large files along blank lines near target size, preserving true 1-based line numbers."""
    chunks: list[tuple[int, list[str]]] = []
    n = len(lines)
    idx = 0
    while idx < n:
        end = min(n, idx + target)
        if end < n:
            split_at = end
            for probe in range(end, max(idx + 120, end - 60), -1):
                if not lines[probe - 1].strip():
                    split_at = probe
                    break
            end = split_at
        chunks.append((start_line + idx, lines[idx:end]))
        idx = end
    return chunks


def _heuristic_tag(block: str, lang: LanguageSpec) -> str:
    scannable = "\n".join(lang.strip_line_comment(ln) for ln in block.splitlines())
    if lang.side_effect_re.search(scannable):
        return "changes data"
    if re.search(r"\b(assert|validate|verify|check|guard|raise|throw|panic|err\s*!=\s*nil|if\s+not)\b", scannable, re.IGNORECASE):
        return "check"
    if re.search(r"\b(if|else|elif|switch|match|case|when|policy|allow|deny|route)\b", scannable, re.IGNORECASE):
        return "rule"
    if re.search(r"[+\-*/%]=|math\.|sum\(|round\(|avg|score|calc|parse|format|hash", scannable, re.IGNORECASE):
        return "math"
    return "glue"


def _heuristic_label(block_lines: list[str]) -> str:
    for ln in block_lines:
        s = ln.strip()
        if s:
            cleaned = re.sub(r"\s+", " ", s)
            return cleaned[:78] + ("…" if len(cleaned) > 78 else "")
    return "Code block"


def offline_story(lines: list[str], lang: LanguageSpec, *, start_line: int = 1) -> dict:
    """Zero-API fallback: chunks by blank lines and auto-tags using language heuristics."""
    steps: list[dict] = []
    block_start: int | None = None

    for rel_i, line in enumerate(lines + [""], start=0):
        line_no = start_line + rel_i
        if line.strip() and block_start is None:
            block_start = rel_i
        elif not line.strip() and block_start is not None:
            block_lines = lines[block_start:rel_i]
            meaningful = [ln for ln in block_lines if not lang.is_boilerplate_line(ln.strip())]
            if meaningful:
                block_text = "\n".join(block_lines)
                tag = _heuristic_tag(block_text, lang)
                label = _heuristic_label(meaningful)
                steps.append(
                    {
                        "text": f"Section: {label}",
                        "tag": tag,
                        "lines": [[start_line + block_start, line_no - 1]],
                    }
                )
            block_start = None

    return {
        "summary": f"Offline mode ({lang.name}): structural blocks with heuristic tags — run without --offline for full AI prose.",
        "steps": steps,
        "example_run": [],
    }


def build_story(
    source_text: str,
    *,
    title: str = "stdin",
    path: Path | str | None = None,
    lang_override: str | None = None,
    llm_config: LLMConfig | None = None,
    model_override: str | None = None,
    api_key: str | None = None,
    api_base: str | None = None,
    api_version: str | None = None,
    extra_headers: dict[str, str] | None = None,
    offline: bool = False,
    start_line: int | None = None,
    end_line: int | None = None,
) -> StoryResult:
    """Analyze source code (any language, any size, any model) and return a verified StoryResult."""
    t0 = time.perf_counter()
    all_lines = source_text.splitlines()
    first_line = all_lines[0] if all_lines else ""
    lang = detect_language(path or title, override=lang_override, first_line=first_line)

    lo = max(1, start_line or 1)
    hi = min(len(all_lines), end_line or len(all_lines))
    if lo > hi and all_lines:
        raise ValueError(f"Invalid line range {lo}:{hi} for file with {len(all_lines)} lines.")

    sliced_lines = all_lines[lo - 1 : hi] if all_lines else []
    line_offset = lo - 1

    hint = Path(path) if path is not None else None
    cfg = llm_config or resolve_llm_config(
        model=model_override,
        api_key=api_key,
        api_base=api_base,
        api_version=api_version,
        extra_headers=extra_headers,
        hint_path=hint,
    )

    if offline:
        raw_story = offline_story(sliced_lines, lang, start_line=lo)
    elif len(sliced_lines) <= cfg.chunk_threshold:
        raw_story = _call_llm(title, sliced_lines, lang, cfg=cfg, start_line=lo)
    else:
        chunks = _split_chunks(sliced_lines, start_line=lo, target=cfg.chunk_target)
        merged_steps: list[dict] = []
        summaries: list[str] = []
        example_run: list[str] = []
        total_chunks = len(chunks)
        for idx, (chunk_start, chunk_lines) in enumerate(chunks, start=1):
            chunk_end = chunk_start + len(chunk_lines) - 1
            note = f"Part {idx}/{total_chunks} (lines {chunk_start}–{chunk_end})"
            part = _call_llm(title, chunk_lines, lang, cfg=cfg, start_line=chunk_start, chunk_note=note)
            if part.get("summary"):
                summaries.append(str(part["summary"]).strip())
            merged_steps.extend(part.get("steps") or [])
            if not example_run and part.get("example_run"):
                example_run = list(part.get("example_run") or [])
        raw_story = {
            "summary": summaries[0] if summaries else f"Explains {title} across {total_chunks} sections.",
            "steps": merged_steps,
            "example_run": example_run,
        }

    validated = validate(raw_story, len(sliced_lines), line_offset=line_offset)
    verified = verify(validated, sliced_lines, lang, line_offset=line_offset)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    return StoryResult(
        title=title,
        path=str(path or title),
        language=lang,
        lines=sliced_lines,
        story=verified,
        model=cfg.model,
        offline=offline,
        elapsed_ms=elapsed_ms,
        line_offset=line_offset,
        api_base=cfg.api_base,
    )


EXPLAIN_PROMPT = """You are a patient, crystal-clear senior engineer tutoring a developer on a specific slice of code.
Respond ONLY with a valid JSON object (no markdown fences, no extra prose):

{
  "answer": "clear, intuitive explanation directly answering the user's question in 2-5 concise sentences",
  "line_by_line": ["L12: what this line actually does and why", "L13: ..."],
  "example": "optional short concrete input -> output walkthrough with real numbers/values",
  "gotcha": "optional important edge case, pitfall, or subtle behavior to watch out for"
}

Rules:
- Ground every claim in the numbered source lines provided.
- Explain WHY and HOW the data flows, not just syntax keywords.
- Keep it crisp, scannable, and beginner-friendly without dumbing down domain terms.
- Omit or leave empty any optional field if not genuinely helpful."""


def _offline_explain(
    lines: list[str],
    lang: LanguageSpec,
    *,
    start_line: int,
    step_text: str,
    question: str,
) -> dict:
    """Deterministic local breakdown when running in --offline mode."""
    line_notes: list[str] = []
    side_re = lang.side_effect_re
    found_effects: list[str] = []
    for idx, raw in enumerate(lines, start=start_line):
        stripped = raw.strip()
        if not stripped or lang.is_boilerplate_line(stripped):
            continue
        scannable = lang.strip_line_comment(raw)
        has_effect = bool(side_re.search(scannable))
        if has_effect:
            found_effects.append(f"L{idx}")
        role = "performs I/O or mutates state" if has_effect else "executes logic/assignment"
        snippet = re.sub(r"\s+", " ", stripped)[:64]
        line_notes.append(f"L{idx}: {role} — `{snippet}`")

    gotcha = (
        f"Lines {', '.join(found_effects)} touch external I/O, logging, or mutable state."
        if found_effects
        else "Run without Offline mode to get full AI-powered Q&A for custom questions."
    )
    return {
        "answer": (
            f"Offline breakdown for \"{step_text}\" (asked: \"{question}\"): "
            f"this block spans {len(lines)} line(s) of {lang.name} starting at L{start_line}. "
            "Disable Offline mode for deep natural-language tutoring."
        ),
        "line_by_line": line_notes[:12],
        "example": "",
        "gotcha": gotcha,
    }


def explain_step(
    source_text: str,
    *,
    title: str,
    step_text: str,
    line_ranges: list[list[int]],
    question: str = "Explain this part more simply and walk through what happens step by step.",
    path: Path | str | None = None,
    lang_override: str | None = None,
    llm_config: LLMConfig | None = None,
    offline: bool = False,
) -> dict:
    """Provide a deeper explanation for a specific step / line range in a file."""
    t0 = time.perf_counter()
    all_lines = source_text.splitlines()
    first_line = all_lines[0] if all_lines else ""
    lang = detect_language(path or title, override=lang_override, first_line=first_line)

    # Extract focused lines + small surrounding context window
    flat = [ln for pair in line_ranges for ln in pair] if line_ranges else [1, min(len(all_lines), 20)]
    lo = max(1, min(flat))
    hi = min(len(all_lines), max(flat))
    focus_lines = all_lines[lo - 1 : hi] if all_lines else []

    ctx_lo = max(1, lo - 15)
    ctx_hi = min(len(all_lines), hi + 15)
    context_lines = all_lines[ctx_lo - 1 : ctx_hi] if all_lines else []

    hint = Path(path) if path is not None else None
    cfg = llm_config or resolve_llm_config(hint_path=hint)

    if offline:
        data = _offline_explain(focus_lines, lang, start_line=lo, step_text=step_text, question=question)
    else:
        import litellm

        litellm.drop_params = True
        range_label = ", ".join(f"L{a}–L{b}" if a != b else f"L{a}" for a, b in (line_ranges or [[lo, hi]]))
        user_msg = (
            f"File: {title} (Language: {lang.name})\n"
            f"Target step ({range_label}): {step_text}\n"
            f"User question: {question}\n\n"
            f"--- Surrounding code context (lines {ctx_lo}–{ctx_hi}) ---\n"
            f"{number_lines(context_lines, start_line=ctx_lo)}\n\n"
            f"--- Focused lines ({range_label}) ---\n"
            f"{number_lines(focus_lines, start_line=lo)}"
        )
        kwargs = cfg.to_completion_kwargs()
        kwargs["messages"] = [
            {"role": "system", "content": EXPLAIN_PROMPT},
            {"role": "user", "content": user_msg},
        ]
        try:
            resp = litellm.completion(**kwargs)
        except Exception as exc:
            raise _format_llm_error(exc, cfg) from exc

        content = resp.choices[0].message.content
        raw = (
            "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content).strip()
            if isinstance(content, list)
            else (content or "").strip()
        )
        try:
            data = _extract_json(raw)
        except json.JSONDecodeError:
            data = {"answer": raw, "line_by_line": [], "example": "", "gotcha": ""}

    return {
        "answer": str(data.get("answer") or "").strip(),
        "line_by_line": [str(x).strip() for x in (data.get("line_by_line") or []) if str(x).strip()][:16],
        "example": str(data.get("example") or "").strip(),
        "gotcha": str(data.get("gotcha") or "").strip(),
        "model": "offline" if offline else cfg.model,
        "elapsed_ms": int((time.perf_counter() - t0) * 1000),
    }


__all__ = [
    "CHUNK_TARGET",
    "CHUNK_THRESHOLD",
    "DEFAULT_MODEL",
    "LLMConfig",
    "StoryResult",
    "build_story",
    "explain_step",
    "load_env_files",
    "number_lines",
    "offline_story",
    "resolve_llm_config",
    "resolve_model",
]
