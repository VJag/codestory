"""LLM & offline story analyzer — multi-provider via LiteLLM, supports any language and file size."""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

from codestory.languages import LanguageSpec, detect_language
from codestory.verify import validate, verify

DEFAULT_MODEL = "gemini/gemini-3.5-flash-lite"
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

    def to_payload(self) -> dict:
        return {
            "title": self.title,
            "path": self.path,
            "language": self.language.to_client_dict(),
            "lines": self.lines,
            "line_offset": self.line_offset,
            "story": self.story,
            "meta": {
                "model": "offline" if self.offline else self.model,
                "offline": self.offline,
                "elapsed_ms": self.elapsed_ms,
            },
        }


def load_env_files(hint_path: Path | None = None) -> None:
    """Load .env from target directory, repo parent, cwd, and ~/.config/codestory/.env."""
    candidates: list[Path] = []
    if hint_path is not None:
        base = hint_path if hint_path.is_dir() else hint_path.parent
        for parent in (base, *base.parents[:4]):
            candidates.append(parent / ".env")
    candidates.append(Path.cwd() / ".env")
    candidates.append(Path.home() / ".config" / "codestory" / ".env")

    seen: set[Path] = set()
    for candidate in candidates:
        resolved = candidate.resolve()
        if resolved not in seen and resolved.is_file():
            seen.add(resolved)
            load_dotenv(resolved, override=False)


def resolve_model(override: str | None = None) -> str:
    """Resolve provider-prefixed LiteLLM model string."""
    raw = (
        override
        or os.environ.get("CODESTORY_MODEL")
        or os.environ.get("GEMINI_MODEL")
        or DEFAULT_MODEL
    ).strip()
    if "/" in raw:
        return raw
    low = raw.lower()
    if low.startswith("claude-"):
        return f"anthropic/{raw}"
    if low.startswith(("gpt-", "o1", "o3", "o4")):
        return f"openai/{raw}"
    if low.startswith("gemini-"):
        return f"gemini/{raw}"
    return f"gemini/{raw}"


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

    # Fallback: slice from first '{' to last '}'
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        candidate = text[start : end + 1]
        data = json.loads(candidate)
        if isinstance(data, dict):
            return data

    raise json.JSONDecodeError("Could not parse JSON object from model output", text, 0)


def _api_key_for_model(model: str) -> str | None:
    provider = model.split("/", 1)[0].lower() if "/" in model else ""
    env_map = {
        "gemini": "GEMINI_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
        "openai": "OPENAI_API_KEY",
        "openrouter": "OPENROUTER_API_KEY",
        "groq": "GROQ_API_KEY",
        "mistral": "MISTRAL_API_KEY",
    }
    env_var = env_map.get(provider)
    if not env_var:
        return None
    key = os.getenv(env_var)
    if not key:
        raise RuntimeError(
            f"Missing {env_var} for model '{model}'. "
            f"Set {env_var} in .env or environment, pass --model, or run with --offline."
        )
    return key


def _call_llm(
    title: str,
    lines: list[str],
    lang: LanguageSpec,
    *,
    model: str,
    start_line: int = 1,
    chunk_note: str = "",
) -> dict:
    import litellm

    litellm.drop_params = True
    api_key = _api_key_for_model(model)

    header = f"File: {title} (Language: {lang.name})"
    if chunk_note:
        header += f" — {chunk_note}"
    user_msg = f"{header}\n\n{number_lines(lines, start_line=start_line)}"

    kwargs: dict = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_msg},
        ],
        "max_tokens": 4096,
        "temperature": 0.2,
    }
    if api_key:
        kwargs["api_key"] = api_key

    last_err: Exception | None = None
    for attempt in range(2):
        resp = litellm.completion(**kwargs)
        raw = (resp.choices[0].message.content or "").strip()
        try:
            return _extract_json(raw)
        except json.JSONDecodeError as exc:
            last_err = exc
            if attempt == 0:
                kwargs["messages"] = [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_msg + "\n\nIMPORTANT: Return ONLY strict valid JSON."},
                ]
    raise RuntimeError(f"Model returned invalid JSON twice: {last_err}") from last_err


def _split_chunks(lines: list[str], *, start_line: int = 1, target: int = CHUNK_TARGET) -> list[tuple[int, list[str]]]:
    """Split large files along blank lines near target size, preserving true 1-based line numbers."""
    chunks: list[tuple[int, list[str]]] = []
    n = len(lines)
    idx = 0
    while idx < n:
        end = min(n, idx + target)
        if end < n:
            # Look backward up to 60 lines for a blank line boundary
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
            # Skip pure boilerplate blocks in offline mode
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
    model_override: str | None = None,
    offline: bool = False,
    start_line: int | None = None,
    end_line: int | None = None,
) -> StoryResult:
    """Analyze source code (any language, any size) and return a verified StoryResult."""
    t0 = time.perf_counter()
    all_lines = source_text.splitlines()
    first_line = all_lines[0] if all_lines else ""
    lang = detect_language(path or title, override=lang_override, first_line=first_line)

    # Optional line range slice (1-based inclusive)
    lo = max(1, start_line or 1)
    hi = min(len(all_lines), end_line or len(all_lines))
    if lo > hi and all_lines:
        raise ValueError(f"Invalid line range {lo}:{hi} for file with {len(all_lines)} lines.")

    sliced_lines = all_lines[lo - 1 : hi] if all_lines else []
    line_offset = lo - 1
    model = resolve_model(model_override)

    if offline:
        raw_story = offline_story(sliced_lines, lang, start_line=lo)
    elif len(sliced_lines) <= CHUNK_THRESHOLD:
        raw_story = _call_llm(title, sliced_lines, lang, model=model, start_line=lo)
    else:
        chunks = _split_chunks(sliced_lines, start_line=lo)
        merged_steps: list[dict] = []
        summaries: list[str] = []
        example_run: list[str] = []
        total_chunks = len(chunks)
        for idx, (chunk_start, chunk_lines) in enumerate(chunks, start=1):
            chunk_end = chunk_start + len(chunk_lines) - 1
            note = f"Part {idx}/{total_chunks} (lines {chunk_start}–{chunk_end})"
            part = _call_llm(title, chunk_lines, lang, model=model, start_line=chunk_start, chunk_note=note)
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
        model=model,
        offline=offline,
        elapsed_ms=elapsed_ms,
        line_offset=line_offset,
    )
