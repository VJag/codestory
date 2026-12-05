from pathlib import Path

from codestory.config import normalize_model, resolve_llm_config, resolve_model


def test_normalize_model_passes_future_and_prefixed_models_through():
    assert normalize_model("gemini-3.5-flash-lite") == "gemini/gemini-3.5-flash-lite"
    assert normalize_model("claude-sonnet-5-5") == "anthropic/claude-sonnet-5-5"
    assert normalize_model("gpt-6-mini") == "openai/gpt-6-mini"
    assert normalize_model("deepseek-reasoner") == "deepseek/deepseek-reasoner"
    assert normalize_model("grok-4") == "xai/grok-4"
    # Provider/model strings always pass verbatim
    assert normalize_model("future_provider/super-model-v9") == "future_provider/super-model-v9"
    assert normalize_model("bedrock/anthropic.claude-v3") == "bedrock/anthropic.claude-v3"
    # Unknown bare model passes verbatim unless talking to a custom api_base
    assert normalize_model("some-future-model") == "some-future-model"
    assert normalize_model("my-local-vllm-model", has_api_base=True) == "openai/my-local-vllm-model"


def test_auto_detects_provider_from_present_key(monkeypatch, tmp_path: Path):
    for var in (
        "CODESTORY_MODEL",
        "CODESTORY_API_BASE",
        "GEMINI_MODEL",
        "GEMINI_API_KEY",
        "ANTHROPIC_API_KEY",
        "OPENAI_API_KEY",
        "OPENROUTER_API_KEY",
        "DEEPSEEK_API_KEY",
        "XAI_API_KEY",
        "GROQ_API_KEY",
        "MISTRAL_API_KEY",
    ):
        monkeypatch.delenv(var, raising=False)

    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert resolve_model(hint_path=tmp_path) == "openai/gpt-4o-mini"


def test_universal_env_and_toml_config(monkeypatch, tmp_path: Path):
    for var in ("CODESTORY_MODEL", "CODESTORY_API_KEY", "CODESTORY_API_BASE", "CODESTORY_EXTRA_HEADERS"):
        monkeypatch.delenv(var, raising=False)

    (tmp_path / ".codestory.toml").write_text(
        'model = "my-enterprise-model"\n'
        'api_base = "https://llm.internal/v1"\n'
        'max_tokens = 2048\n'
        '[extra_headers]\n'
        'X-Team = "platform"\n',
        encoding="utf-8",
    )

    cfg = resolve_llm_config(api_key="universal-key", hint_path=tmp_path)
    assert cfg.model == "openai/my-enterprise-model"
    assert cfg.api_base == "https://llm.internal/v1"
    assert cfg.api_key == "universal-key"
    assert cfg.max_tokens == 2048
    assert cfg.extra_headers == {"X-Team": "platform"}

    kwargs = cfg.to_completion_kwargs()
    assert kwargs["model"] == "openai/my-enterprise-model"
    assert kwargs["api_key"] == "universal-key"
    assert kwargs["api_base"] == "https://llm.internal/v1"
    assert kwargs["extra_headers"] == {"X-Team": "platform"}
