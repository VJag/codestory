import json
from pathlib import Path

from codestory.analyzer import _extract_json, _split_chunks, build_story, resolve_model
from codestory.render import render_story_html


def test_resolve_model_prefixes():
    assert resolve_model("gemini-3.5-flash-lite") == "gemini/gemini-3.5-flash-lite"
    assert resolve_model("claude-sonnet-4-5") == "anthropic/claude-sonnet-4-5"
    assert resolve_model("gpt-4o-mini") == "openai/gpt-4o-mini"
    assert resolve_model("ollama/qwen2.5-coder:7b") == "ollama/qwen2.5-coder:7b"


def test_extract_json_handles_fences_and_prose():
    raw = 'Here is the JSON:\n```json\n{"summary": "ok", "steps": []}\n```\nDone.'
    assert _extract_json(raw) == {"summary": "ok", "steps": []}


def test_split_chunks_preserves_line_numbers():
    lines = [f"line {i}" if i % 10 else "" for i in range(1, 501)]
    chunks = _split_chunks(lines, start_line=1, target=200)
    assert len(chunks) >= 2
    assert chunks[0][0] == 1
    reconstructed = []
    for start, part in chunks:
        assert start == len(reconstructed) + 1
        reconstructed.extend(part)
    assert reconstructed == lines


def test_offline_story_works_across_examples():
    examples_dir = Path(__file__).resolve().parents[1] / "examples"
    for sample in examples_dir.iterdir():
        res = build_story(sample.read_text(), title=sample.name, path=sample, offline=True)
        assert res.story["steps"], f"expected steps for {sample.name}"
        html = render_story_html(res)
        assert "mountStory" in html
        assert sample.name in html


def test_line_slice_keeps_original_line_numbers():
    src = "\n".join(f"x_{i} = {i}" for i in range(1, 31))
    res = build_story(src, title="slice.py", path="slice.py", offline=True, start_line=10, end_line=20)
    assert res.line_offset == 9
    assert len(res.lines) == 11
    first_range = res.story["steps"][0]["lines"][0]
    assert first_range[0] >= 10
    assert first_range[1] <= 20
    payload = json.loads(json.dumps(res.to_payload()))
    assert payload["line_offset"] == 9
