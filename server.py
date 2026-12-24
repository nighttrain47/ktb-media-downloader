"""
KTB Media Downloader v3.0 — Local HTTP + SSE server (Python stdlib only).
Binds strictly to 127.0.0.1 and serves the Lucian UX/UI web frontend from web/.
"""

from __future__ import annotations

import argparse
import json
import mimetypes
import os
import queue
import re
import subprocess
import sys
import threading
import urllib.parse
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import downloader as dl

APP_ROOT = Path(__file__).resolve().parent
DEFAULT_WEB_DIR = APP_ROOT / "web"
DEFAULT_CONFIG_PATH = APP_ROOT / "config.json"
DEFAULT_COOKIES_DIR = APP_ROOT / "cookies"

MAX_JSON_BODY = 1 * 1024 * 1024        # 1 MB
MAX_COOKIE_BODY = 6 * 1024 * 1024      # 6 MB (JSON wrapper around <=5 MB cookies.txt)

_ALLOWED_ORIGINS_RE = re.compile(r"^https?://(127\.0\.0\.1|localhost)(:\d+)?$", re.IGNORECASE)
_ITEM_ACTION_RE = re.compile(r"^/api/queue/([a-zA-Z0-9_-]+)/(cancel|retry)$")
_ITEM_DELETE_RE = re.compile(r"^/api/queue/([a-zA-Z0-9_-]+)$")

mimetypes.add_type("text/css", ".css")
mimetypes.add_type("application/javascript", ".js")


def _open_local_path(target: str) -> None:
    path = Path(target)
    if not path.exists():
        raise FileNotFoundError(f"Path does not exist: {target}")
    if sys.platform.startswith("win"):
        if path.is_file():
            subprocess.Popen(["explorer", f"/select,{path}"])
        else:
            os.startfile(str(path))  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", str(path if path.is_dir() else path.parent)])
    else:
        subprocess.Popen(["xdg-open", str(path if path.is_dir() else path.parent)])


def _browse_folder(initial_dir: str = "") -> str:
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        try:
            selected = filedialog.askdirectory(initialdir=initial_dir or str(Path.home() / "Downloads"))
            return str(selected or "")
        finally:
            root.destroy()
    except Exception:
        return ""


class _KTBServer(ThreadingHTTPServer):
    allow_reuse_address = True
    daemon_threads = True

    def __init__(
        self,
        server_address: tuple[str, int],
        handler_cls: type[BaseHTTPRequestHandler],
        manager: dl.DownloadManager,
        web_dir: Path,
    ):
        self.manager = manager
        self.web_dir = web_dir.resolve()
        self.shutdown_event = threading.Event()
        super().__init__(server_address, handler_cls)

    def server_close(self) -> None:
        self.shutdown_event.set()
        super().server_close()

    def handle_error(self, request: Any, client_address: Any) -> None:
        exc = sys.exc_info()[1]
        if isinstance(exc, (BrokenPipeError, ConnectionResetError, ConnectionAbortedError)):
            return
        super().handle_error(request, client_address)


class _RequestHandler(BaseHTTPRequestHandler):
    server: _KTBServer  # type: ignore[assignment]
    protocol_version = "HTTP/1.1"

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return

    # ── Response helpers ──
    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _send_error_json(self, message: str, status: int = 400) -> None:
        self._send_json({"error": dl._strip_ansi(message)}, status=status)

    def _check_origin(self) -> bool:
        origin = self.headers.get("Origin")
        if not origin:
            return True
        if _ALLOWED_ORIGINS_RE.match(origin.strip()):
            return True
        self._send_error_json("Forbidden origin.", status=HTTPStatus.FORBIDDEN)
        return False

    def _read_json(self, max_bytes: int = MAX_JSON_BODY) -> dict[str, Any]:
        length_hdr = self.headers.get("Content-Length")
        if length_hdr is None:
            return {}
        try:
            length = int(length_hdr)
        except ValueError as exc:
            raise ValueError("Invalid Content-Length header.") from exc
        if length < 0:
            raise ValueError("Invalid Content-Length header.")
        if length > max_bytes:
            raise OverflowError(f"Request body exceeds limit ({max_bytes} bytes).")
        if length == 0:
            return {}
        raw = self.rfile.read(length)
        try:
            data = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, ValueError) as exc:
            raise ValueError("Invalid JSON request body.") from exc
        if not isinstance(data, dict):
            raise ValueError("JSON body must be an object.")
        return data

    # ── Static serving ──
    def _serve_static(self, raw_path: str) -> None:
        decoded = urllib.parse.unquote(raw_path or "/")
        if decoded == "/":
            decoded = "/index.html"
        rel = decoded.lstrip("/")
        if not rel or "\x00" in rel:
            self._send_error_json("Not found.", status=HTTPStatus.NOT_FOUND)
            return
        candidate = (self.server.web_dir / rel).resolve()
        try:
            candidate.relative_to(self.server.web_dir)
        except ValueError:
            self._send_error_json("Forbidden.", status=HTTPStatus.FORBIDDEN)
            return
        if not candidate.is_file():
            self._send_error_json("Not found.", status=HTTPStatus.NOT_FOUND)
            return
        data = candidate.read_bytes()
        ctype, _ = mimetypes.guess_type(str(candidate))
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", f"{ctype or 'application/octet-stream'}; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    # ── SSE streaming ──
    def _handle_sse(self) -> None:
        sub = self.server.manager.subscribe()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "keep-alive")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        def write_event(event: str, data: Any) -> None:
            payload = f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
            self.wfile.write(payload.encode("utf-8"))
            self.wfile.flush()

        try:
            write_event("snapshot", {
                "items": self.server.manager.list_items(),
                "cookie_file": self.server.manager.cookie_file_status(),
            })
            while not self.server.shutdown_event.is_set():
                try:
                    msg = sub.get(timeout=1.0)
                    write_event(msg["event"], msg["data"])
                except queue.Empty:
                    # Periodic SSE heartbeat keeps connection alive & detects disconnects.
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError):
            pass
        finally:
            self.server.manager.unsubscribe(sub)

    # ── HTTP verbs ──
    def do_GET(self) -> None:  # noqa: N802
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path == "/api/events":
            self._handle_sse()
            return
        if path == "/api/health":
            self._send_json({
                "version": dl.APP_VERSION,
                "env": dl.probe_environment(),
                "cookie_file": self.server.manager.cookie_file_status(),
                "max_concurrent": self.server.manager.max_concurrent,
            })
            return
        if path == "/api/config":
            self._send_json({
                "config": self.server.manager.config_store.load(),
                "cookie_file": self.server.manager.cookie_file_status(),
                "options": {
                    "qualities": [{"index": i, "label": v[1]} for i, v in dl.QUALITY_MAP.items()],
                    "audio_bitrates": [{"index": i, "label": b[0]} for i, b in enumerate(dl.AUDIO_BITRATES)],
                    "sub_langs": [{"index": i, "label": s[0]} for i, s in enumerate(dl.SUB_LANG_PRESETS)],
                    "video_containers": dl.VIDEO_CONTAINERS,
                    "audio_containers": dl.AUDIO_CONTAINERS,
                    "thumb_containers": dl.THUMB_CONTAINERS,
                    "browsers": dl.COOKIE_BROWSERS,
                },
            })
            return
        if path == "/api/cookies/profiles":
            browser = (qs.get("browser") or [""])[0]
            self._send_json({
                "browser": browser.lower(),
                "profiles": dl.discover_browser_profiles(browser),
            })
            return
        if path == "/api/queue":
            self._send_json({"items": self.server.manager.list_items()})
            return
        if path.startswith("/api/"):
            self._send_error_json("API endpoint not found.", status=HTTPStatus.NOT_FOUND)
            return

        self._serve_static(path)

    def do_POST(self) -> None:  # noqa: N802
        if not self._check_origin():
            return
        path = urllib.parse.urlparse(self.path).path
        try:
            max_bytes = MAX_COOKIE_BODY if path == "/api/cookies/upload" else MAX_JSON_BODY
            body = self._read_json(max_bytes=max_bytes)

            if path == "/api/config":
                updated = self.server.manager.config_store.save(body)
                self._send_json({"config": updated})
                return

            if path == "/api/cookies/upload":
                filename = str(body.get("filename") or "cookies.txt")
                content = body.get("content")
                if not isinstance(content, str):
                    raise ValueError("Cookie content must be a UTF-8 string.")
                status = self.server.manager.save_cookie_file(filename, content.encode("utf-8"))
                self._send_json({"cookie_file": status})
                return

            if path == "/api/scan":
                url = str(body.get("url") or "")
                override = {
                    k: body[k]
                    for k in ("cookies_mode", "cookies_browser", "cookies_profile")
                    if k in body
                }
                result = self.server.manager.scan(url, cookie_override=override or None)
                self._send_json(result)
                return

            if path == "/api/thumbnail/save":
                url = str(body.get("url") or "")
                save_dir = str(body.get("save_dir") or "")
                ext = str(body.get("ext") or "jpg")
                overwrite = bool(body.get("overwrite", True))
                override = {
                    k: body[k]
                    for k in ("cookies_mode", "cookies_browser", "cookies_profile")
                    if k in body
                }
                saved = self.server.manager.save_thumbnail(
                    url, save_dir=save_dir, ext=ext, overwrite=overwrite, cookie_override=override or None
                )
                self._send_json({"saved_path": saved})
                return

            if path == "/api/queue":
                params = body.get("params") if isinstance(body.get("params"), dict) else {}
                start_now = bool(body.get("start_immediately", False))
                raw_items = body.get("items")
                added: list[dict[str, Any]] = []
                if isinstance(raw_items, list):
                    for entry in raw_items:
                        if not isinstance(entry, dict):
                            continue
                        added.append(self.server.manager.enqueue(
                            str(entry.get("url") or ""),
                            title=entry.get("title"),
                            duration=entry.get("duration"),
                            thumbnail_url=entry.get("thumbnail_url"),
                            params=params,
                            start_immediately=False,
                        ))
                    if start_now:
                        self.server.manager.start_queue()
                else:
                    added.append(self.server.manager.enqueue(
                        str(body.get("url") or ""),
                        title=body.get("title"),
                        duration=body.get("duration"),
                        thumbnail_url=body.get("thumbnail_url"),
                        params=params,
                        start_immediately=start_now,
                    ))
                self._send_json({"added": added, "items": self.server.manager.list_items()}, status=HTTPStatus.CREATED)
                return

            if path == "/api/queue/start":
                started = self.server.manager.start_queue()
                self._send_json({"started": started, "items": self.server.manager.list_items()})
                return

            if path == "/api/queue/clear":
                cleared = self.server.manager.clear_finished()
                self._send_json({"cleared": cleared, "items": self.server.manager.list_items()})
                return

            m = _ITEM_ACTION_RE.match(path)
            if m:
                item_id, action = m.group(1), m.group(2)
                res = (
                    self.server.manager.cancel_item(item_id)
                    if action == "cancel"
                    else self.server.manager.retry_item(item_id)
                )
                if res is None:
                    self._send_error_json("Queue item not found.", status=HTTPStatus.NOT_FOUND)
                else:
                    self._send_json({"item": res})
                return

            if path == "/api/open-dir":
                target = str(body.get("path") or self.server.manager.config_store.load().get("save_path") or "")
                if not target:
                    raise ValueError("Path is required.")
                os.makedirs(target, exist_ok=True) if not Path(target).suffix else None
                _open_local_path(target)
                self._send_json({"ok": True, "path": target})
                return

            if path == "/api/browse-dir":
                initial = str(body.get("initial_dir") or self.server.manager.config_store.load().get("save_path") or "")
                self._send_json({"path": _browse_folder(initial)})
                return

            self._send_error_json("API endpoint not found.", status=HTTPStatus.NOT_FOUND)
        except OverflowError as exc:
            self.close_connection = True
            # Drain modest oversized bodies on loopback so Windows clients receive 413 instead of TCP RST.
            try:
                rem = min(int(self.headers.get("Content-Length") or 0), 16 * 1024 * 1024)
                while rem > 0:
                    chunk = self.rfile.read(min(rem, 65536))
                    if not chunk:
                        break
                    rem -= len(chunk)
            except (OSError, ValueError):
                pass
            self._send_error_json(str(exc), status=HTTPStatus.REQUEST_ENTITY_TOO_LARGE)
        except FileNotFoundError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.NOT_FOUND)
        except ValueError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.BAD_REQUEST)
        except RuntimeError as exc:
            self._send_error_json(str(exc), status=HTTPStatus.BAD_GATEWAY)
        except Exception as exc:
            self._send_error_json(f"Internal error: {exc}", status=HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_DELETE(self) -> None:  # noqa: N802
        if not self._check_origin():
            return
        path = urllib.parse.urlparse(self.path).path

        if path == "/api/cookies/upload":
            status = self.server.manager.delete_cookie_file()
            self._send_json({"cookie_file": status})
            return

        m = _ITEM_DELETE_RE.match(path)
        if m:
            ok = self.server.manager.remove_item(m.group(1))
            if not ok:
                self._send_error_json("Queue item not found.", status=HTTPStatus.NOT_FOUND)
            else:
                self._send_json({"removed": m.group(1)})
            return

        self._send_error_json("API endpoint not found.", status=HTTPStatus.NOT_FOUND)


def create_server(
    host: str = "127.0.0.1",
    port: int = 8765,
    manager: dl.DownloadManager | None = None,
    web_dir: Path | None = None,
) -> _KTBServer:
    if host != "127.0.0.1":
        raise ValueError("Server must bind strictly to 127.0.0.1.")
    if manager is None:
        cfg_store = dl.ConfigStore(DEFAULT_CONFIG_PATH)
        manager = dl.DownloadManager(cfg_store, DEFAULT_COOKIES_DIR)
    target_web = Path(web_dir) if web_dir is not None else DEFAULT_WEB_DIR
    try:
        return _KTBServer((host, port), _RequestHandler, manager, target_web)
    except OSError:
        if port == 0:
            raise
        return _KTBServer((host, 0), _RequestHandler, manager, target_web)


def main() -> None:
    parser = argparse.ArgumentParser(description="KTB Media Downloader v3.0 local web server")
    parser.add_argument("--port", type=int, default=8765, help="Preferred port on 127.0.0.1")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    args = parser.parse_args()

    srv = create_server(host="127.0.0.1", port=args.port)
    actual_port = srv.server_address[1]
    url = f"http://127.0.0.1:{actual_port}"
    print(f"KTB Media Downloader v{dl.APP_VERSION} running at {url}")
    print("Press Ctrl+C to stop.")

    if not args.no_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()

    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
    finally:
        srv.shutdown()
        srv.server_close()


if __name__ == "__main__":
    main()
