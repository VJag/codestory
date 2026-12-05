from pathlib import Path

from codestory.languages import detect_language, is_text_source_file, list_source_files


def test_detects_major_languages():
    cases = {
        "main.go": "go",
        "app.tsx": "typescript",
        "server.rs": "rust",
        "OrderService.java": "java",
        "query.sql": "sql",
        "Dockerfile": "dockerfile",
        "Dockerfile.prod": "dockerfile",
        "deploy.tf": "hcl",
        "script.sh": "shell",
        "unknown.xyz": "text",
    }
    for filename, expected_id in cases.items():
        assert detect_language(filename).id == expected_id


def test_detects_shebang_when_no_extension():
    assert detect_language("run", first_line="#!/usr/bin/env python3").id == "python"
    assert detect_language("run", first_line="#!/bin/bash").id == "shell"


def test_override_language_supports_custom_names():
    spec = detect_language("file.foo", override="Zig")
    assert spec.name == "Zig"
    assert spec.id == "zig"


def test_strip_line_comment_ignores_strings():
    go = detect_language("a.go")
    assert go.strip_line_comment('url := "https://example.com" // real comment').strip() == 'url := "https://example.com"'


def test_list_source_files_skips_binaries_and_hidden(tmp_path: Path):
    (tmp_path / "app.go").write_text("package main\nfunc main() {}\n")
    (tmp_path / "img.png").write_bytes(b"\x89PNG\x00\x00")
    git_dir = tmp_path / ".git"
    git_dir.mkdir()
    (git_dir / "config").write_text("[core]\n")

    found = list_source_files(tmp_path)
    paths = [f["path"] for f in found]
    assert paths == ["app.go"]
    assert not is_text_source_file(tmp_path / "img.png")
