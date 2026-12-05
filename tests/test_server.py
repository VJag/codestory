import json
import threading
import urllib.request
from pathlib import Path

from codestory.analyzer import build_story
from codestory.render import render_story_html
from codestory.server import create_explorer_server, create_single_server


def test_explorer_server_lists_and_builds_in_memory(tmp_path: Path):
    (tmp_path / "hello.go").write_text(
        'package main\n\nimport "fmt"\n\nfunc main() {\n\tfmt.Println("hi")\n}\n'
    )
    (tmp_path / "calc.ts").write_text("export function add(a: number, b: number) {\n  return a + b;\n}\n")

    server = create_explorer_server(tmp_path, default_offline=True, port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"

        # 1. Explorer HTML loads
        html = urllib.request.urlopen(f"{base}/").read().decode()
        assert "CodeStory Explorer" in html

        # 2. File list returns both languages
        files_resp = json.loads(urllib.request.urlopen(f"{base}/api/files").read().decode())
        langs = {f["path"]: f["lang"] for f in files_resp["files"]}
        assert langs == {"calc.ts": "TypeScript", "hello.go": "Go"}

        # 3. Story builds in memory and caches on second request
        s1 = json.loads(urllib.request.urlopen(f"{base}/api/story?file=hello.go&offline=1").read().decode())
        assert s1["language"]["id"] == "go"
        assert s1["meta"]["cached"] is False
        assert len(s1["story"]["steps"]) >= 1

        s2 = json.loads(urllib.request.urlopen(f"{base}/api/story?file=hello.go&offline=1").read().decode())
        assert s2["meta"]["cached"] is True

        # 4. On-demand HTML export works without writing anything to tmp_path
        exported = urllib.request.urlopen(f"{base}/api/export?file=calc.ts&offline=1").read().decode()
        assert "<!doctype html>" in exported.lower()
        assert not list(tmp_path.glob("*.story.html"))

        # 5. Live follow-up explanation endpoint (POST /api/explain) works in explorer mode
        req = urllib.request.Request(
            f"{base}/api/explain",
            data=json.dumps(
                {
                    "file": "hello.go",
                    "step_text": "Prints greeting",
                    "lines": [[5, 7]],
                    "question": "Explain line by line",
                    "offline": True,
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        explained = json.loads(urllib.request.urlopen(req).read().decode())
        assert explained["answer"]
        assert explained["line_by_line"]
    finally:
        server.shutdown()
        server.server_close()


def test_single_server_supports_live_explain():
    src = "def double(x):\n    return x * 2\n"
    res = build_story(src, title="math.py", path="math.py", offline=True)
    html = render_story_html(res)
    server = create_single_server(html, result=res, source_text=src, port=0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        page = urllib.request.urlopen(f"{base}/").read().decode()
        assert "JetBrains Mono" in page
        assert "Needs clarity" in page

        req = urllib.request.Request(
            f"{base}/api/explain",
            data=json.dumps(
                {
                    "step_text": "Doubles x",
                    "lines": [[1, 2]],
                    "question": "Give a simple explanation",
                    "offline": True,
                }
            ).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        ans = json.loads(urllib.request.urlopen(req).read().decode())
        assert "Offline breakdown" in ans["answer"]
        assert ans["line_by_line"]
    finally:
        server.shutdown()
        server.server_close()
