"""In-memory HTTP server for single-file stories and dynamic multi-language repo explorer.

Supports live interactive follow-up explanations (`POST /api/explain`) in BOTH modes.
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

from codestory.analyzer import StoryResult, build_story, explain_step
from codestory.config import LLMConfig, normalize_model, resolve_llm_config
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


def _read_json_body(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length") or "0")
    raw = handler.rfile.read(min(length, 1_000_000)) if length > 0 else b"{}"
    parsed = json.loads(raw.decode("utf-8", errors="replace"))
    return parsed if isinstance(parsed, dict) else {}


def create_single_server(
    html: str,
    *,
    result: StoryResult | None = None,
    source_text: str | None = None,
    llm_config: LLMConfig | None = None,
    port: int = 0,
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer for a single story page + live /api/explain endpoint."""
    body = html.encode("utf-8")
    raw_source = source_text if source_text is not None else ("\n".join(result.lines) if result else "")
    base_cfg = llm_config or resolve_llm_config()

    class _SingleHandler(BaseHTTPRequestHandler):
        def _send_bytes(self, content: bytes, content_type: str, status: HTTPStatus = HTTPStatus.OK) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(content)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(content)

        def _send_json(self, obj: dict, status: HTTPStatus = HTTPStatus.OK) -> None:
            self._send_bytes(json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8", status=status)

        def do_GET(self) -> None:
            self._send_bytes(body, "text/html; charset=utf-8")

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path != "/api/explain":
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
            if not raw_source:
                self._send_json({"error": "Source unavailable for follow-up explanation"}, HTTPStatus.BAD_REQUEST)
                return
            try:
                req = _read_json_body(self)
                step_text = str(req.get("step_text") or "").strip()
                line_ranges = req.get("lines") or []
                question = str(req.get("question") or "").strip() or "Explain this part more simply."
                offline = bool(req.get("offline", result.offline if result else False))
                header_key = (self.headers.get("X-CodeStory-API-Key") or "").strip() or base_cfg.api_key
                model_param = str(req.get("model") or "").strip() or base_cfg.model
                base_param = str(req.get("api_base") or "").strip() or base_cfg.api_base
                eff_cfg = LLMConfig(
                    model=normalize_model(model_param, has_api_base=bool(base_param)),
                    api_key=header_key,
                    api_base=base_param,
                    api_version=base_cfg.api_version,
                    extra_headers=base_cfg.extra_headers,
                    temperature=base_cfg.temperature,
                    max_tokens=base_cfg.max_tokens,
                )
                ans = explain_step(
                    raw_source,
                    title=result.title if result else "file",
                    path=result.path if result else None,
                    lang_override=result.language.id if result else None,
                    step_text=step_text,
                    line_ranges=line_ranges,
                    question=question,
                    llm_config=eff_cfg,
                    offline=offline,
                )
                self._send_json(ans)
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def log_message(self, *_args: object) -> None:
            return

    return ThreadingHTTPServer(("127.0.0.1", port), _SingleHandler)


def serve_single(
    html: str,
    *,
    result: StoryResult | None = None,
    source_text: str | None = None,
    llm_config: LLMConfig | None = None,
    port: int = 0,
    open_browser: bool = True,
) -> None:
    """Serve a single self-contained story HTML page + live follow-up Q&A from RAM."""
    server = create_single_server(
        html,
        result=result,
        source_text=source_text,
        llm_config=llm_config,
        port=port,
    )
    host, actual_port = server.server_address
    _run_server(server, f"http://{host}:{actual_port}/", open_browser=open_browser, label="CodeStory")


def create_explorer_server(
    root: Path,
    *,
    default_config: LLMConfig | None = None,
    default_model: str | None = None,
    default_offline: bool = False,
    port: int = 0,
) -> ThreadingHTTPServer:
    """Create a ThreadingHTTPServer for browsing and explaining any files under `root` in RAM."""
    root = root.resolve()
    base_cfg = default_config or resolve_llm_config(model=default_model, hint_path=root)
    cache: dict[tuple[str, int, bool, tuple[str, str, str]], StoryResult] = {}
    cache_lock = threading.Lock()

    explorer_html = render_explorer_html(
        root_name=root.name,
        default_model=base_cfg.model,
        default_api_base=base_cfg.api_base or "",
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

    def _effective_config(model_param: str, api_base_param: str, header_api_key: str | None) -> LLMConfig:
        eff_base = api_base_param.strip() or base_cfg.api_base
        raw_model = model_param.strip() or base_cfg.model
        eff_model = normalize_model(raw_model, has_api_base=bool(eff_base))
        eff_key = (header_api_key or "").strip() or base_cfg.api_key
        return LLMConfig(
            model=eff_model,
            api_key=eff_key,
            api_base=eff_base,
            api_version=base_cfg.api_version,
            extra_headers=base_cfg.extra_headers,
            temperature=base_cfg.temperature,
            max_tokens=base_cfg.max_tokens,
            chunk_threshold=base_cfg.chunk_threshold,
            chunk_target=base_cfg.chunk_target,
        )

    def _get_or_build(
        rel_path: str,
        *,
        offline: bool,
        cfg: LLMConfig,
        refresh: bool,
    ) -> tuple[StoryResult, bool]:
        target = _safe_resolve(rel_path)
        mtime_ns = target.stat().st_mtime_ns
        cfg_key = ("offline", "", "") if offline else cfg.cache_key()
        key = (rel_path, mtime_ns, offline, cfg_key)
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
            llm_config=cfg,
            offline=offline,
        )
        with cache_lock:
            stale = [k for k in cache if k[0] == rel_path and k[2] == offline and k[3] == cfg_key and k[1] != mtime_ns]
            for k in stale:
                del cache[k]
            cache[key] = result
        return result, False

    class _ExplorerHandler(BaseHTTPRequestHandler):
        def _send_bytes(
            self,
            content: bytes,
            content_type: str,
            status: HTTPStatus = HTTPStatus.OK,
            extra_headers: dict[str, str] | None = None,
        ) -> None:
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
                self._send_json(
                    {
                        "root": root.name,
                        "files": files,
                        "default_model": base_cfg.model,
                        "default_api_base": base_cfg.api_base or "",
                    }
                )
                return

            if route in ("/api/story", "/api/export"):
                rel_path = (qs.get("file") or [""])[0].strip()
                if not rel_path:
                    self._send_json({"error": "Missing 'file' query parameter"}, HTTPStatus.BAD_REQUEST)
                    return
                offline = (qs.get("offline") or ["0"])[0].lower() in ("1", "true", "yes")
                model_param = (qs.get("model") or [""])[0]
                api_base_param = (qs.get("api_base") or [""])[0]
                refresh = (qs.get("refresh") or ["0"])[0].lower() in ("1", "true", "yes")
                header_key = self.headers.get("X-CodeStory-API-Key")
                cfg = _effective_config(model_param, api_base_param, header_key)
                try:
                    result, cached = _get_or_build(rel_path, offline=offline, cfg=cfg, refresh=refresh)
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

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path != "/api/explain":
                self._send_json({"error": "Not found"}, HTTPStatus.NOT_FOUND)
                return
            try:
                req = _read_json_body(self)
                rel_path = str(req.get("file") or "").strip()
                if not rel_path:
                    self._send_json({"error": "Missing 'file'"}, HTTPStatus.BAD_REQUEST)
                    return
                target = _safe_resolve(rel_path)
                text = target.read_text(encoding="utf-8", errors="replace")
                offline = bool(req.get("offline", False))
                cfg = _effective_config(
                    str(req.get("model") or ""),
                    str(req.get("api_base") or ""),
                    self.headers.get("X-CodeStory-API-Key"),
                )
                ans = explain_step(
                    text,
                    title=target.name,
                    path=rel_path,
                    step_text=str(req.get("step_text") or "").strip(),
                    line_ranges=req.get("lines") or [],
                    question=str(req.get("question") or "").strip() or "Explain this part more simply.",
                    llm_config=cfg,
                    offline=offline,
                )
                self._send_json(ans)
            except PermissionError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.FORBIDDEN)
            except FileNotFoundError as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
            except Exception as exc:
                self._send_json({"error": str(exc)}, HTTPStatus.INTERNAL_SERVER_ERROR)

        def log_message(self, *_args: object) -> None:
            return

    return ThreadingHTTPServer(("127.0.0.1", port), _ExplorerHandler)


def serve_directory(
    root: Path,
    *,
    default_config: LLMConfig | None = None,
    default_model: str | None = None,
    default_offline: bool = False,
    port: int = 0,
    open_browser: bool = True,
) -> None:
    """Start the in-memory Repo Explorer web app for `root`."""
    server = create_explorer_server(
        root,
        default_config=default_config,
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
