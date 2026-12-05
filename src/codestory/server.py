"""In-memory HTTP server for single-file stories and dynamic multi-language repo explorer.

Nothing is written to disk unless the user explicitly exports.
"""

from __future__ import annotations

import json
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from codestory.analyzer import StoryResult, build_story, resolve_model
from codestory.languages import list_source_files
from codestory.render import render_explorer_html, render_story_html


def _run_server(server: ThreadingHTTPServer, url: str, *, open_browser: bool, label: str) -> None:
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    print(f"{label}: {url}  (in memory — Ctrl+C to stop)", flush=True)
    if open_browser:
        webbrowser.open(url)
    try:
        while thread.is_alive():
            thread.join(timeout=0.5)
    except KeyboardInterrupt:
        print("\nStopped.", flush=True)
    finally:
        server.shutdown()
        server.server_close()


def serve_single(
    html: str,
    *,
    port: int = 0,
    open_browser: bool = True,
) -> None:
    """Serve a single self-contained story HTML page from RAM."""
    body = html.encode("utf-8")

    class _SingleHandler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", port), _SingleHandler)
    host, actual_port = server.server_address
    _run_server(server, f"http://{host}:{actual_port}/", open_browser=open_browser, label="CodeStory")


def create_explorer_server(
    root: Path,
    *,
    default_model: str | None = None,
    default_offline: bool = False,
    port: int = 0,
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer for browsing and explaining any files under `root` in RAM."""
    root = root.resolve()
    resolved_default_model = resolve_model(default_model)
    cache: dict[tuple[str, int, bool, str], StoryResult] = {}
    cache_lock = threading.Lock()

    explorer_html = render_explorer_html(
        root_name=root.name,
        default_model=resolved_default_model,
        default_offline=default_offline,
    ).encode("utf-8")

    def _safe_resolve(rel_path: str) -> Path:
        candidate = (root / rel_path).resolve()
        try:
            candidate.relative_to(root)
        except ValueError as exc:
            raise PermissionError("Path outside repository root") from exc
        if not candidate.is_file():
            raise FileNotFoundError(f"Not found: {rel_path}")
        return candidate

    def _get_or_build(rel_path: str, *, offline: bool, model: str, refresh: bool) -> tuple[StoryResult, bool]:
        target = _safe_resolve(rel_path)
        mtime_ns = target.stat().st_mtime_ns
        key = (rel_path, mtime_ns, offline, "offline" if offline else model)
        if not refresh:
            with cache_lock:
                hit = cache.get(key)
            if hit is not None:
                return hit, True

        text = target.read_text(encoding="utf-8", errors="replace")
        result = build_story(
            text,
            title=target.name,
            path=rel_path,
            model_override=model,
            offline=offline,
        )
        with cache_lock:
            # Drop stale versions of the same file
            stale = [k for k in cache if k[0] == rel_path and k[2] == offline and k[3] == key[3] and k[1] != mtime_ns]
            for k in stale:
                del cache[k]
            cache[key] = result
        return result, False

    class _ExplorerHandler(BaseHTTPRequestHandler):
        def _send_bytes(self, content: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK, extra_headers: dict[str, str] | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra_headers or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(content)

        def _send_json(self, obj: dict | list, status: HTTPStatus = HTTPStatus.OK) -> None:
            self._send_bytes(json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8", status=status)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            route = parsed.path
            qs = parse_qs(parsed.query)

            if route in ("/", "/index.html"):
                self._send_bytes(explorer_html, "text/html; charset=utf-8")
                return

            if route == "/api/files":
                files = list_source_files(root)
                self._send_json({"root": root.name, "files": files, "default_model": resolved_default_model})
                return

            if route in ("/api/story", "/api/export"):
                rel_path = (qs.get("file") or [""])[0].strip()
                if not rel_path:
                    self._send_json({"error": "Missing 'file' query parameter"}, HTTPStatus.BAD_REQUEST)
                    return
                offline = (qs.get("offline") or ["0"])[0].lower() in ("1", "true", "yes")
                model = (qs.get("model") or [resolved_default_model])[0].strip() or resolved_default_model
                refresh = (qs.get("refresh") or ["0"])[0].lower() in ("1", "true", "yes")
                try:
                    result, cached = _get_or_build(rel_path, offline=offline, model=model, refresh=refresh)
                except PermissionError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.FORBIDDEN)
                    return
                except FileNotFoundError as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
                    return
                except Exception as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)
                    return

                if route == "/api/export":
                    html = render_story_html(result).encode("utf-8")
                    filename = f"{Path(rel_path).name}.story.html"
                    self._send_bytes(
                        html,
                        "text/html; charset=utf-8",
                        extra_headers={"Content-Disposition": f'attachment; filename="{filename}"'},
                    )
                    return

                payload = result.to_payload()
                payload["meta"]["cached"] = cached
                self._send_json(payload)
                return

            self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)

        def log_message(self, *_args: object) -> None:
            return

    return ThreadingHTTPServer(("127.0.0.1", port), _ExplorerHandler)


def serve_directory(
    root: Path,
    *,
    default_model: str | None = None,
    default_offline: bool = False,
    port: int = 0,
    open_browser: bool = True,
) -> None:
    """Start the in-memory Repo Explorer web app for `root`."""
    server = create_explorer_server(
        root,
        default_model=default_model,
        default_offline=default_offline,
        port=port,
    )
    host, actual_port = server.server_address
    _run_server(
        server,
        f"http://{host}:{actual_port}/",
        open_browser=open_browser,
        label=f"CodeStory Explorer ({root.resolve().name})",
    )
