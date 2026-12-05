"""Future-proof LLM configuration — works with any LiteLLM provider, key, or custom endpoint.

Resolution order (highest wins):
  1. Explicit CLI flags / function arguments (--model, --api-key, --api-base, ...)
  2. Environment variables (CODESTORY_MODEL, CODESTORY_API_KEY, CODESTORY_API_BASE, ...)
  3. Optional TOML config (.codestory.toml in project/cwd or ~/.config/codestory/config.toml)
  4. Auto-detected provider from whichever standard API key is set in the environment
  5. Fallback default (gemini/gemini-3.5-flash-lite)

Never hardcodes a fixed provider allowlist: any current or future LiteLLM provider
(Gemini, Anthropic, OpenAI, Azure, Bedrock, Vertex, OpenRouter, Ollama, vLLM,
LM Studio, DeepSeek, xAI, Together, custom OpenAI-compatible gateways, etc.)
works without code changes.
"""

from __future__ import annotations

import json
import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

DEFAULT_MODEL = "gemini/gemini-3.5-flash-lite"

# Used ONLY when the user has not specified --model / CODESTORY_MODEL / config.toml
_AUTO_PROVIDER_DEFAULTS: tuple[tuple[str, str], ...] = (
    ("GEMINI_API_KEY", "gemini/gemini-3.5-flash-lite"),
    ("ANTHROPIC_API_KEY", "anthropic/claude-sonnet-4-5"),
    ("OPENAI_API_KEY", "openai/gpt-4o-mini"),
    ("OPENROUTER_API_KEY", "openrouter/google/gemini-2.5-flash"),
    ("DEEPSEEK_API_KEY", "deepseek/deepseek-chat"),
    ("XAI_API_KEY", "xai/grok-3-mini"),
    ("GROQ_API_KEY", "groq/llama-3.3-70b-versatile"),
    ("MISTRAL_API_KEY", "mistral/mistral-small-latest"),
)

# Convenience prefix inference for common bare model names (unknown names pass through untouched!)
_BARE_PREFIX_MAP: tuple[tuple[tuple[str, ...], str], ...] = (
    (("gemini-",), "gemini"),
    (("claude-",), "anthropic"),
    (("gpt-", "o1-", "o1", "o3-", "o3", "o4-"), "openai"),
    (("deepseek-",), "deepseek"),
    (("grok-",), "xai"),
    (("mistral-", "codestral-"), "mistral"),
)


@dataclass(frozen=True)
class LLMConfig:
    """Provider-agnostic LLM settings passed straight through to LiteLLM."""

    model: str = DEFAULT_MODEL
    api_key: str | None = None
    api_base: str | None = None
    api_version: str | None = None
    extra_headers: dict[str, str] = field(default_factory=dict)
    temperature: float = 0.2
    max_tokens: int = 4096
    chunk_threshold: int = 450
    chunk_target: int = 350

    def cache_key(self) -> tuple[str, str, str]:
        return (self.model, self.api_base or "", self.api_version or "")

    def to_completion_kwargs(self) -> dict:
        """Build kwargs for `litellm.completion(...)` without leaking unset values."""
        kwargs: dict = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "temperature": self.temperature,
        }
        if self.api_key:
            kwargs["api_key"] = self.api_key
        if self.api_base:
            kwargs["api_base"] = self.api_base
        if self.api_version:
            kwargs["api_version"] = self.api_version
        if self.extra_headers:
            kwargs["extra_headers"] = dict(self.extra_headers)
        return kwargs


def load_env_files(hint_path: Path | None = None) -> None:
    """Load .env from target directory, repo parents, cwd, and ~/.config/codestory/.env."""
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


def load_toml_config(hint_path: Path | None = None) -> dict:
    """Load optional .codestory.toml (project/cwd) or ~/.config/codestory/config.toml."""
    candidates: list[Path] = []
    if hint_path is not None:
        base = hint_path if hint_path.is_dir() else hint_path.parent
        for parent in (base, *base.parents[:4]):
            candidates.append(parent / ".codestory.toml")
    candidates.append(Path.cwd() / ".codestory.toml")
    candidates.append(Path.home() / ".config" / "codestory" / "config.toml")

    for candidate in candidates:
        if candidate.is_file():
            try:
                data = tomllib.loads(candidate.read_text(encoding="utf-8"))
                return data if isinstance(data, dict) else {}
            except (OSError, tomllib.TOMLDecodeError):
                return {}
    return {}


def _auto_detect_model() -> str:
    """Pick a default model matching whichever provider key is present in the environment."""
    if os.environ.get("GEMINI_MODEL"):
        return os.environ["GEMINI_MODEL"].strip()
    for env_var, default_model in _AUTO_PROVIDER_DEFAULTS:
        if os.environ.get(env_var):
            return default_model
    return DEFAULT_MODEL


def normalize_model(raw: str, *, has_api_base: bool = False) -> str:
    """Normalize bare model names while passing any `provider/model` or custom name cleanly."""
    name = raw.strip()
    if "/" in name:
        return name

    # When talking to a custom OpenAI-compatible base URL (vLLM, LM Studio, gateway, etc.)
    # and the user gave a bare model id, route via LiteLLM's openai/ compatible adapter.
    if has_api_base:
        return f"openai/{name}"

    low = name.lower()
    for prefixes, provider in _BARE_PREFIX_MAP:
        if any(low == p or low.startswith(p) for p in prefixes):
            return f"{provider}/{name}"

    # Unknown future model name: pass straight through to LiteLLM without guessing.
    return name


def _parse_extra_headers(raw_env: str | None, override: dict[str, str] | None = None) -> dict[str, str]:
    headers: dict[str, str] = {}
    if raw_env:
        try:
            parsed = json.loads(raw_env)
            if isinstance(parsed, dict):
                headers.update({str(k): str(v) for k, v in parsed.items()})
        except json.JSONDecodeError:
            pass
    if override:
        headers.update({str(k): str(v) for k, v in override.items()})
    return headers


def resolve_model(override: str | None = None, *, api_base: str | None = None, hint_path: Path | None = None) -> str:
    """Resolve the model string from CLI override, env vars, config file, or detected keys."""
    cfg = load_toml_config(hint_path)
    effective_base = api_base or os.environ.get("CODESTORY_API_BASE") or cfg.get("api_base")
    raw = (
        override
        or os.environ.get("CODESTORY_MODEL")
        or (str(cfg["model"]) if cfg.get("model") else None)
        or _auto_detect_model()
    )
    return normalize_model(str(raw), has_api_base=bool(effective_base))


def resolve_llm_config(
    *,
    model: str | None = None,
    api_key: str | None = None,
    api_base: str | None = None,
    api_version: str | None = None,
    extra_headers: dict[str, str] | None = None,
    temperature: float | None = None,
    max_tokens: int | None = None,
    hint_path: Path | None = None,
) -> LLMConfig:
    """Build a complete provider-agnostic LLMConfig from args, env, and optional config.toml."""
    cfg = load_toml_config(hint_path)

    eff_base = (api_base or os.environ.get("CODESTORY_API_BASE") or cfg.get("api_base") or "").strip() or None
    eff_key = (api_key or os.environ.get("CODESTORY_API_KEY") or cfg.get("api_key") or "").strip() or None
    eff_version = (api_version or os.environ.get("CODESTORY_API_VERSION") or cfg.get("api_version") or "").strip() or None

    raw_model = (
        model
        or os.environ.get("CODESTORY_MODEL")
        or (str(cfg["model"]) if cfg.get("model") else None)
        or _auto_detect_model()
    )
    eff_model = normalize_model(str(raw_model), has_api_base=bool(eff_base))

    toml_headers = cfg.get("extra_headers") if isinstance(cfg.get("extra_headers"), dict) else {}
    merged_headers = {str(k): str(v) for k, v in toml_headers.items()}
    merged_headers.update(_parse_extra_headers(os.environ.get("CODESTORY_EXTRA_HEADERS"), extra_headers))

    eff_temp = (
        temperature
        if temperature is not None
        else float(os.environ.get("CODESTORY_TEMPERATURE", cfg.get("temperature", 0.2)))
    )
    eff_max_tokens = (
        max_tokens
        if max_tokens is not None
        else int(os.environ.get("CODESTORY_MAX_TOKENS", cfg.get("max_tokens", 4096)))
    )
    chunk_threshold = int(os.environ.get("CODESTORY_CHUNK_THRESHOLD", cfg.get("chunk_threshold", 450)))
    chunk_target = int(os.environ.get("CODESTORY_CHUNK_TARGET", cfg.get("chunk_target", 350)))

    return LLMConfig(
        model=eff_model,
        api_key=eff_key,
        api_base=eff_base,
        api_version=eff_version,
        extra_headers=merged_headers,
        temperature=eff_temp,
        max_tokens=eff_max_tokens,
        chunk_threshold=chunk_threshold,
        chunk_target=chunk_target,
    )
