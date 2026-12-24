"""
KTB Media Downloader v3.0 — Core engine (stdlib + yt-dlp only).
Handles URL/cookie validation, browser profile discovery, config persistence,
environment probing, thumbnail saving, and concurrent download queue management.
"""

from __future__ import annotations

import configparser
import copy
import importlib.metadata
import json
import os
import queue
import re
import shutil
import subprocess
import threading
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any, Callable

import yt_dlp

APP_VERSION = "3.0"
MAX_CONCURRENT = 2
MAX_COOKIE_FILE_BYTES = 5 * 1024 * 1024  # 5 MB

STATUS_PENDING = "pending"
STATUS_DOWNLOADING = "downloading"
STATUS_PROCESSING = "processing"
STATUS_DONE = "done"
STATUS_ERROR = "error"
STATUS_CANCELLED = "cancelled"

COOKIE_BROWSERS = ["firefox", "chrome", "edge", "brave"]

QUALITY_MAP: dict[int, tuple[str, str]] = {
    0: ("bestvideo+bestaudio/best", "Best available"),
    1: ("bestvideo[height<=2160]+bestaudio/best", "4K · 2160p"),
    2: ("bestvideo[height<=1440]+bestaudio/best", "2K · 1440p"),
    3: ("bestvideo[height<=1080]+bestaudio/best", "Full HD · 1080p"),
    4: ("bestvideo[height<=720]+bestaudio/best", "HD · 720p"),
    5: ("bestvideo[height<=480]+bestaudio/best", "SD · 480p"),
    6: ("bestvideo[height<=360]+bestaudio/best", "Low · 360p"),
}

AUDIO_BITRATES: list[tuple[str, str]] = [
    ("320 kbps (High)", "320"),
    ("256 kbps", "256"),
    ("192 kbps (Std)", "192"),
    ("128 kbps", "128"),
    ("Best Source", "0"),
]

SUB_LANG_PRESETS: list[tuple[str, list[str]]] = [
    ("", []),
    ("VI + EN", ["vi", "en"]),
    ("Vietnamese", ["vi"]),
    ("English", ["en"]),
    ("Japanese", ["ja"]),
    ("All Available", ["all"]),
]

VIDEO_CONTAINERS = ["mp4", "mkv", "webm", "avi", "mov"]
AUDIO_CONTAINERS = ["mp3", "m4a", "aac", "flac", "wav", "opus", "ogg"]
SUB_CONTAINERS = ["srt", "vtt", "ass", "lrc"]
THUMB_CONTAINERS = ["jpg", "png", "webp"]


def _resolve_sub_langs(sub_lang_index: int) -> list[str]:
    if 0 <= sub_lang_index < len(SUB_LANG_PRESETS):
        return list(SUB_LANG_PRESETS[sub_lang_index][1])
    return []

_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_COOKIE_HEADERS = ("# netscape http cookie file", "# http cookie file")


def _strip_ansi(text: str) -> str:
    """Remove ANSI terminal escape sequences from yt-dlp messages."""
    return _ANSI_ESCAPE_RE.sub("", text or "").strip()


def _sanitize_filename(name: str) -> str:
    """Sanitize a string into a safe Windows filename stem."""
    cleaned = re.sub(r'[<>:"/\\|?*\x00-\x1f]+', "_", (name or "").strip())
    cleaned = cleaned.rstrip(" .")
    return (cleaned[:160].rstrip(" .")) or "thumbnail"


def _unique_filepath(path: str) -> str:
    """Return path if unused, otherwise append (1), (2), ... before extension."""
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    idx = 1
    while True:
        candidate = f"{base} ({idx}){ext}"
        if not os.path.exists(candidate):
            return candidate
        idx += 1


def _pick_best_thumbnail_url(info: dict | None) -> str | None:
    """Return the highest-resolution http(s) thumbnail URL from yt-dlp info."""
    if not info:
        return None
    thumbs = info.get("thumbnails") or []
    best_url = None
    best_score = (-1, -1, -1)
    for t in thumbs:
        if not isinstance(t, dict):
            continue
        url = t.get("url") or ""
        if not url.startswith(("http://", "https://")):
            continue
        w = int(t.get("width") or 0)
        h = int(t.get("height") or 0)
        pref = int(t.get("preference") or 0)
        ext = (t.get("ext") or "").lower()
        non_webp = 0 if ext == "webp" else 1
        score = (w * h, pref, non_webp)
        if score > best_score:
            best_score = score
            best_url = url
    if best_url:
        return best_url
    fallback = info.get("thumbnail")
    if isinstance(fallback, str) and fallback.startswith(("http://", "https://")):
        return fallback
    return None


def _find_tool(name: str, app_root: Path | None = None) -> str | None:
    """Resolve tool path from local bin/ first, then fall back to PATH."""
    root = Path(app_root) if app_root is not None else Path(__file__).resolve().parent
    bin_dir = root / "bin"
    for candidate in (bin_dir / f"{name}.exe", bin_dir / name):
        if candidate.is_file():
            return str(candidate)
    return shutil.which(name)


def _is_local_bin(tool_path: str | None) -> bool:
    return bool(tool_path) and Path(tool_path).parent == Path(__file__).resolve().parent / "bin"


def _default_ydl_runtime_opts() -> dict:
    """Enable all supported JS runtimes so yt-dlp can solve YouTube EJS challenges."""
    runtimes: dict[str, dict[str, Any]] = {}
    for key, exe in (("deno", "deno"), ("node", "node"), ("bun", "bun"), ("quickjs", "qjs")):
        local_path = _find_tool(exe)
        runtimes[key] = {"path": local_path} if _is_local_bin(local_path) else {}
    return {"js_runtimes": runtimes}


def validate_http_url(url: str) -> str:
    """Ensure url uses http/https scheme and has a non-empty host."""
    cleaned = (url or "").strip()
    if not cleaned:
        raise ValueError("URL cannot be empty.")
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
        raise ValueError("Only http:// and https:// URLs are allowed.")
    return cleaned


def validate_cookies_content(raw_bytes: bytes) -> tuple[str, int]:
    """Validate Netscape cookies.txt bytes and return (normalized_text, cookie_count)."""
    if not raw_bytes:
        raise ValueError("Cookie file is empty.")
    if len(raw_bytes) > MAX_COOKIE_FILE_BYTES:
        raise ValueError(f"Cookie file exceeds {MAX_COOKIE_FILE_BYTES // (1024 * 1024)} MB limit.")
    if b"\x00" in raw_bytes:
        raise ValueError("Cookie file must be plain text (binary data detected).")
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("Cookie file must be valid UTF-8 text.") from exc

    lines = text.splitlines()
    has_header = False
    cookie_rows = 0
    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            low = stripped.lower()
            if any(low.startswith(h) for h in _COOKIE_HEADERS):
                has_header = True
            # HttpOnly cookies are valid lines prefixed with '#HttpOnly_'
            if stripped.startswith("#HttpOnly_"):
                cols = stripped[len("#HttpOnly_"):].split("\t")
                if len(cols) >= 7:
                    cookie_rows += 1
            continue
        cols = line.split("\t")
        if len(cols) >= 7:
            cookie_rows += 1

    if cookie_rows == 0:
        hint = (
            "No 7-column cookie rows found."
            if has_header
            else "Expected Netscape HTTP Cookie File format (tab-separated, 7 columns)."
        )
        raise ValueError(f"Invalid cookies.txt format: {hint}")

    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    if not has_header:
        normalized = "# Netscape HTTP Cookie File\n" + normalized
    if not normalized.endswith("\n"):
        normalized += "\n"
    return normalized, cookie_rows


def _default_browser_base_dirs() -> dict[str, Path]:
    appdata = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    local = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    return {
        "firefox": appdata / "Mozilla" / "Firefox",
        "chrome": local / "Google" / "Chrome" / "User Data",
        "edge": local / "Microsoft" / "Edge" / "User Data",
        "brave": local / "BraveSoftware" / "Brave-Browser" / "User Data",
    }


def discover_browser_profiles(
    browser: str,
    base_dirs: dict[str, Path] | None = None,
) -> list[dict[str, str]]:
    """Return discovered browser profiles as [{'id': folder, 'label': display_name}]."""
    b = (browser or "").strip().lower()
    if b not in COOKIE_BROWSERS:
        return []
    dirs = base_dirs if base_dirs is not None else _default_browser_base_dirs()
    base = dirs.get(b)
    if not base or not Path(base).exists():
        return []
    base = Path(base)

    profiles: list[dict[str, str]] = []
    if b == "firefox":
        ini_path = base / "profiles.ini"
        if not ini_path.is_file():
            return []
        cp = configparser.RawConfigParser()
        try:
            cp.read(ini_path, encoding="utf-8")
        except (OSError, configparser.Error):
            return []
        for section in cp.sections():
            if not section.startswith("Profile"):
                continue
            rel_path = cp.get(section, "Path", fallback="").strip()
            if not rel_path:
                continue
            folder = Path(rel_path).name
            name = cp.get(section, "Name", fallback=folder).strip() or folder
            is_default = cp.get(section, "Default", fallback="0").strip() == "1"
            label = f"{name} (Default)" if is_default else name
            profiles.append({"id": folder, "label": label})
        return profiles

    # Chromium family: chrome, edge, brave
    info_cache: dict[str, Any] = {}
    local_state = base / "Local State"
    if local_state.is_file():
        try:
            state = json.loads(local_state.read_text(encoding="utf-8"))
            raw_cache = (state.get("profile") or {}).get("info_cache") or {}
            if isinstance(raw_cache, dict):
                info_cache = raw_cache
        except (OSError, ValueError):
            info_cache = {}

    seen: set[str] = set()
    for folder, meta in info_cache.items():
        if not isinstance(folder, str) or not (base / folder).is_dir():
            continue
        display = str((meta or {}).get("name") or folder).strip()
        label = f"{display} ({folder})" if display and display != folder else folder
        profiles.append({"id": folder, "label": label})
        seen.add(folder)

    # Fallback scan for Default / Profile * directories absent from Local State
    try:
        for child in sorted(base.iterdir()):
            if not child.is_dir() or child.name in seen:
                continue
            if child.name == "Default" or child.name.startswith("Profile "):
                profiles.append({"id": child.name, "label": child.name})
    except OSError:
        pass
    return profiles


def build_cookie_opts(
    cookies_mode: str,
    browser: str = "",
    profile: str = "",
    cookiefile: str = "",
) -> dict[str, Any]:
    """Build yt-dlp cookie options from mode ('none', 'browser', 'file')."""
    mode = (cookies_mode or "none").strip().lower()
    if mode in ("", "none"):
        return {}
    if mode == "browser":
        b = (browser or "").strip().lower()
        if b not in COOKIE_BROWSERS:
            raise ValueError(f"Unsupported browser: {browser!r}. Choose from {', '.join(COOKIE_BROWSERS)}.")
        prof = (profile or "").strip()
        if prof:
            return {"cookiesfrombrowser": (b, prof)}
        return {"cookiesfrombrowser": (b,)}
    if mode == "file":
        path = (cookiefile or "").strip()
        if not path:
            raise ValueError("No cookies.txt file uploaded or configured.")
        p = Path(path)
        if not p.is_file() or p.stat().st_size == 0:
            raise ValueError("Configured cookies.txt file is missing or empty.")
        return {"cookiefile": str(p)}
    raise ValueError(f"Unknown cookies mode: {cookies_mode!r}.")


def probe_environment() -> dict[str, Any]:
    """Inspect local yt-dlp, yt-dlp-ejs, ffmpeg, and JS runtimes."""
    ytdlp_version = getattr(getattr(yt_dlp, "version", None), "__version__", "unknown")
    try:
        ejs_version: str | None = importlib.metadata.version("yt-dlp-ejs")
    except importlib.metadata.PackageNotFoundError:
        ejs_version = None

    ffmpeg_path = _find_tool("ffmpeg")
    js_found: dict[str, str] = {}
    for name, exe in (("deno", "deno"), ("node", "node"), ("bun", "bun"), ("quickjs", "qjs")):
        found = _find_tool(exe) or (_find_tool("quickjs") if name == "quickjs" else None)
        if found:
            js_found[name] = found

    warnings: list[str] = []
    if not ffmpeg_path:
        warnings.append("FFmpeg not found in PATH — HD merging, audio conversion, and embedding may fail.")
    if not js_found:
        warnings.append("No JS runtime (Node/Deno/Bun/QuickJS) found — YouTube EJS challenges may fail.")
    if not ejs_version:
        warnings.append("yt-dlp-ejs is not installed — run: pip install --upgrade \"yt-dlp[default]\".")

    return {
        "yt_dlp": {"ok": True, "version": ytdlp_version},
        "yt_dlp_ejs": {"ok": bool(ejs_version), "version": ejs_version},
        "ffmpeg": {"ok": bool(ffmpeg_path), "path": ffmpeg_path},
        "js_runtimes": {"ok": bool(js_found), "available": list(js_found.keys())},
        "warnings": warnings,
    }


def download_and_save_thumbnail(
    thumb_url: str,
    save_dir: str,
    title: str,
    ext: str = "jpg",
    overwrite: bool = True,
) -> str:
    """Fetch thumbnail image and save as JPG/PNG/WEBP (converts with ffmpeg if needed)."""
    os.makedirs(save_dir, exist_ok=True)
    req = urllib.request.Request(thumb_url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = resp.read()
        content_type = (resp.headers.get("Content-Type") or "").lower()
    if not data:
        raise RuntimeError("Downloaded thumbnail is empty.")

    target_ext = (ext or "jpg").lower().lstrip(".")
    if target_ext == "jpeg":
        target_ext = "jpg"
    if target_ext not in THUMB_CONTAINERS:
        target_ext = "jpg"

    src_ext = "jpg"
    if "png" in content_type or data[:8] == b"\x89PNG\r\n\x1a\n":
        src_ext = "png"
    elif "webp" in content_type or (data[:4] == b"RIFF" and data[8:12] == b"WEBP"):
        src_ext = "webp"

    out_path = os.path.join(save_dir, f"{_sanitize_filename(title)}.{target_ext}")
    if not overwrite:
        out_path = _unique_filepath(out_path)

    ffmpeg = _find_tool("ffmpeg")
    if src_ext != target_ext and ffmpeg:
        tmp_src = out_path + f".src.{src_ext}"
        try:
            Path(tmp_src).write_bytes(data)
            res = subprocess.run(
                [ffmpeg, "-y", "-loglevel", "error", "-i", tmp_src, out_path],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if res.returncode != 0:
                raise RuntimeError(_strip_ansi(res.stderr) or "FFmpeg thumbnail conversion failed.")
            return out_path
        finally:
            try:
                if os.path.exists(tmp_src):
                    os.remove(tmp_src)
            except OSError:
                pass

    # Same format or no ffmpeg: save bytes with actual extension when conversion isn't possible
    if src_ext != target_ext and not ffmpeg:
        out_path = os.path.join(save_dir, f"{_sanitize_filename(title)}.{src_ext}")
        if not overwrite:
            out_path = _unique_filepath(out_path)
    Path(out_path).write_bytes(data)
    return out_path


class ConfigStore:
    """Thread-safe JSON config store with atomic writes and corrupt-file recovery."""

    DEFAULTS: dict[str, Any] = {
        "save_path": str(Path.home() / "Downloads"),
        "format_mode": "video",
        "quality_index": 0,
        "audio_bitrate_index": 0,
        "container": "mp4",
        "sub_lang_index": 0,
        "chk_subs": False,
        "chk_thumb": False,
        "chk_meta": True,
        "chk_overwrite": False,
        "cookies_mode": "none",
        "cookies_browser": "firefox",
        "cookies_profile": "",
        "theme": "light",
        "lang": "",
    }

    def __init__(self, config_path: Path):
        self.config_path = Path(config_path)
        self._lock = threading.Lock()

    def load(self) -> dict[str, Any]:
        with self._lock:
            data = copy.deepcopy(self.DEFAULTS)
            if not self.config_path.is_file():
                return data
            try:
                raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return data
            if isinstance(raw, dict):
                for key in self.DEFAULTS:
                    if key in raw:
                        data[key] = raw[key]
            return data

    def save(self, updates: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(updates, dict):
            raise ValueError("Config updates must be an object.")
        with self._lock:
            current = copy.deepcopy(self.DEFAULTS)
            if self.config_path.is_file():
                try:
                    raw = json.loads(self.config_path.read_text(encoding="utf-8"))
                    if isinstance(raw, dict):
                        for key in self.DEFAULTS:
                            if key in raw:
                                current[key] = raw[key]
                except (OSError, ValueError):
                    pass

            for key, value in updates.items():
                if key not in self.DEFAULTS:
                    continue
                if key == "format_mode" and value not in ("video", "audio", "subs", "thumb"):
                    continue
                if key == "cookies_mode" and value not in ("none", "browser", "file"):
                    continue
                if key == "cookies_browser" and str(value).lower() not in COOKIE_BROWSERS:
                    continue
                if key == "theme" and value not in ("light", "dark"):
                    continue
                if key == "lang" and value not in ("", "en", "vi"):
                    continue
                if key in ("quality_index", "audio_bitrate_index", "sub_lang_index"):
                    try:
                        value = max(0, int(value))
                    except (TypeError, ValueError):
                        continue
                if key.startswith("chk_"):
                    value = bool(value)
                if key in ("save_path", "container", "cookies_profile"):
                    value = str(value or "")
                current[key] = value

            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            tmp_path = self.config_path.with_suffix(self.config_path.suffix + ".tmp")
            tmp_path.write_text(json.dumps(current, indent=2, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp_path, self.config_path)
            return current


class _YtdlpLogger:
    _VISIBLE_PREFIXES = (
        "[download]",
        "[ffmpeg]",
        "[Merger]",
        "[ExtractAudio]",
        "[Metadata]",
        "[EmbedSubtitle]",
        "[EmbedThumbnail]",
        "[SubtitlesConvertor]",
        "[ThumbnailsConvertor]",
    )
    _INFO_KEYWORDS = ("subtitle", "thumbnail", "converting", "embedding")

    def __init__(self, emit_log: Callable[[str, str], None], item_id: str):
        self._emit_log = emit_log
        self._item_id = item_id

    def debug(self, msg: str) -> None:
        clean = _strip_ansi(str(msg))
        if clean.startswith(self._VISIBLE_PREFIXES) or (
            clean.startswith("[info]") and any(k in clean.lower() for k in self._INFO_KEYWORDS)
        ):
            self._emit_log(self._item_id, clean)

    def info(self, msg: str) -> None:
        self._emit_log(self._item_id, _strip_ansi(str(msg)))

    def warning(self, msg: str) -> None:
        self._emit_log(self._item_id, f"WARN: {_strip_ansi(str(msg))}")

    def error(self, msg: str) -> None:
        self._emit_log(self._item_id, f"ERR: {_strip_ansi(str(msg))}")


class _DownloadCancelled(Exception):
    pass


class DownloadManager:
    """Thread-safe scan, cookie file, and concurrent download queue manager."""

    def __init__(
        self,
        config_store: ConfigStore,
        cookies_dir: Path,
        ydl_factory: Callable[[dict], Any] | None = None,
        max_concurrent: int = MAX_CONCURRENT,
    ):
        self.config_store = config_store
        self.cookies_dir = Path(cookies_dir)
        self.cookie_file_path = self.cookies_dir / "active.txt"
        self.cookie_meta_path = self.cookies_dir / "active.json"
        self._ydl_factory = ydl_factory or yt_dlp.YoutubeDL
        self.max_concurrent = max(1, int(max_concurrent))

        self._lock = threading.RLock()
        self._items: dict[str, dict[str, Any]] = {}
        self._item_opts: dict[str, dict[str, Any]] = {}
        self._cancel_flags: dict[str, threading.Event] = {}
        self._threads: dict[str, threading.Thread] = {}
        self._subscribers: list[queue.Queue] = []

    # ── Event pub/sub ──
    def subscribe(self) -> queue.Queue:
        q: queue.Queue = queue.Queue(maxsize=256)
        with self._lock:
            self._subscribers.append(q)
        return q

    def unsubscribe(self, q: queue.Queue) -> None:
        with self._lock:
            if q in self._subscribers:
                self._subscribers.remove(q)

    def _emit(self, event: str, data: dict[str, Any]) -> None:
        with self._lock:
            subs = list(self._subscribers)
        payload = {"event": event, "data": data}
        for q in subs:
            try:
                q.put_nowait(payload)
            except queue.Full:
                pass

    def _emit_log(self, item_id: str, message: str, level: str = "info") -> None:
        self._emit("log", {"item_id": item_id, "message": _strip_ansi(message), "level": level})

    # ── Cookie file storage ──
    def save_cookie_file(self, filename: str, raw_bytes: bytes) -> dict[str, Any]:
        normalized, count = validate_cookies_content(raw_bytes)
        safe_name = os.path.basename((filename or "cookies.txt").strip()) or "cookies.txt"
        with self._lock:
            self.cookies_dir.mkdir(parents=True, exist_ok=True)
            tmp = self.cookie_file_path.with_suffix(".tmp")
            tmp.write_text(normalized, encoding="utf-8")
            os.replace(tmp, self.cookie_file_path)
            meta = {"filename": safe_name, "count": count, "size": len(normalized.encode("utf-8"))}
            self.cookie_meta_path.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        self._emit_log("", f"[COOKIE] Saved {safe_name} ({count} entries)")
        return self.cookie_file_status()

    def delete_cookie_file(self) -> dict[str, Any]:
        with self._lock:
            for p in (self.cookie_file_path, self.cookie_meta_path):
                if p.exists():
                    p.unlink()
        self._emit_log("", "[COOKIE] Active cookies.txt removed")
        return self.cookie_file_status()

    def cookie_file_status(self) -> dict[str, Any]:
        with self._lock:
            if not self.cookie_file_path.is_file():
                return {"present": False, "filename": "", "count": 0, "size": 0}
            meta: dict[str, Any] = {}
            if self.cookie_meta_path.is_file():
                try:
                    meta = json.loads(self.cookie_meta_path.read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    meta = {}
            return {
                "present": True,
                "filename": str(meta.get("filename") or "active.txt"),
                "count": int(meta.get("count") or 0),
                "size": int(self.cookie_file_path.stat().st_size),
            }

    def resolve_cookie_opts(self, override: dict[str, Any] | None = None) -> dict[str, Any]:
        cfg = self.config_store.load()
        src = override or {}
        mode = src.get("cookies_mode", cfg.get("cookies_mode", "none"))
        browser = src.get("cookies_browser", cfg.get("cookies_browser", "firefox"))
        profile = src.get("cookies_profile", cfg.get("cookies_profile", ""))
        cookiefile = str(self.cookie_file_path) if self.cookie_file_path.is_file() else ""
        return build_cookie_opts(mode, browser=browser, profile=profile, cookiefile=cookiefile)

    # ── Scan & Thumbnail ──
    def scan(self, url: str, cookie_override: dict[str, Any] | None = None) -> dict[str, Any]:
        clean_url = validate_http_url(url)
        cookie_opts = self.resolve_cookie_opts(cookie_override)
        opts: dict[str, Any] = {
            "quiet": True,
            "no_warnings": True,
            "skip_download": True,
            "extract_flat": "in_playlist",
            **_default_ydl_runtime_opts(),
            **cookie_opts,
        }
        try:
            with self._ydl_factory(opts) as ydl:
                info = ydl.extract_info(clean_url, download=False)
        except Exception as exc:
            raise RuntimeError(_strip_ansi(str(exc))) from exc

        if not info:
            raise RuntimeError("Cannot retrieve target data.")

        raw_entries = info.get("entries")
        if isinstance(raw_entries, list) and len(raw_entries) > 1:
            entries = []
            for e in raw_entries:
                if not isinstance(e, dict):
                    continue
                eu = e.get("url") or e.get("webpage_url") or ""
                if eu and not eu.startswith(("http://", "https://")):
                    eu = f"https://www.youtube.com/watch?v={eu}"
                entries.append({
                    "id": e.get("id") or "",
                    "url": eu,
                    "title": e.get("title") or eu or "Untitled",
                    "duration": e.get("duration"),
                    "thumbnail_url": _pick_best_thumbnail_url(e),
                })
            return {
                "type": "playlist",
                "url": clean_url,
                "title": info.get("title") or "Playlist",
                "uploader": info.get("uploader") or info.get("channel") or "--",
                "count": len(entries),
                "entries": entries,
            }

        formats = info.get("formats") or []
        return {
            "type": "video",
            "id": info.get("id") or "",
            "url": info.get("webpage_url") or clean_url,
            "title": info.get("title") or "Unknown",
            "uploader": info.get("uploader") or info.get("channel") or "--",
            "duration": info.get("duration"),
            "view_count": info.get("view_count"),
            "thumbnail_url": _pick_best_thumbnail_url(info),
            "formats_count": len(formats),
        }

    # ── Options builder ──
    def build_ydl_opts(self, params: dict[str, Any], cookie_opts: dict[str, Any]) -> dict[str, Any]:
        cfg = self.config_store.load()
        merged = {**cfg, **{k: v for k, v in (params or {}).items() if v is not None}}
        save_dir = (merged.get("save_path") or str(Path.home() / "Downloads")).strip()
        mode = str(merged.get("format_mode") or "video").lower()
        overwrite = bool(merged.get("chk_overwrite", False))

        if mode == "thumb":
            ext = str(merged.get("container") or "jpg").lower()
            if ext not in THUMB_CONTAINERS:
                ext = "jpg"
            return {
                "_ktb_thumb_only": True,
                "save_dir": save_dir,
                "ext": ext,
                "overwrites": overwrite,
                **_default_ydl_runtime_opts(),
                **cookie_opts,
            }

        opts: dict[str, Any] = {
            "outtmpl": os.path.join(save_dir, "%(title)s.%(ext)s"),
            "quiet": False,
            "no_warnings": False,
            "overwrites": overwrite,
            "nooverwrites": not overwrite,
            "retries": 5,
            "fragment_retries": 5,
            **_default_ydl_runtime_opts(),
            **cookie_opts,
        }
        ff = _find_tool("ffmpeg")
        if _is_local_bin(ff):
            opts["ffmpeg_location"] = str(Path(ff).parent)

        sub_idx = int(merged.get("sub_lang_index") or 0)
        langs = _resolve_sub_langs(sub_idx)
        opts["postprocessors"] = []

        if mode == "subs":
            if not langs:
                raise ValueError("Please select a subtitle language.")
            ext = str(merged.get("container") or "srt").lower()
            if ext not in SUB_CONTAINERS:
                ext = "srt"
            opts["skip_download"] = True
            opts["writesubtitles"] = True
            opts["writeautomaticsub"] = True
            opts["subtitleslangs"] = langs
            opts["subtitlesformat"] = f"{ext}/best"
            opts["postprocessors"].append({
                "key": "FFmpegSubtitlesConvertor",
                "format": ext,
                "when": "before_dl",
            })
            return opts

        if mode == "audio":
            ext = str(merged.get("container") or "mp3").lower()
            if ext not in AUDIO_CONTAINERS:
                ext = "mp3"
            bi = int(merged.get("audio_bitrate_index") or 0)
            bitrate = AUDIO_BITRATES[bi][1] if 0 <= bi < len(AUDIO_BITRATES) else "320"
            opts["format"] = "bestaudio/best"
            opts["postprocessors"].append({
                "key": "FFmpegExtractAudio",
                "preferredcodec": ext,
                "preferredquality": bitrate,
            })
            if merged.get("chk_subs"):
                if not langs:
                    raise ValueError("Please select a subtitle language.")
                opts["writesubtitles"] = True
                opts["writeautomaticsub"] = True
                opts["subtitleslangs"] = langs
                opts["postprocessors"].append({
                    "key": "FFmpegSubtitlesConvertor",
                    "format": "srt",
                    "when": "before_dl",
                })
        else:
            ext = str(merged.get("container") or "mp4").lower()
            if ext not in VIDEO_CONTAINERS:
                ext = "mp4"
            qi = int(merged.get("quality_index") or 0)
            opts["format"] = QUALITY_MAP.get(qi, QUALITY_MAP[0])[0]
            if ext != "webm":
                opts["merge_output_format"] = ext
            if merged.get("chk_subs"):
                if not langs:
                    raise ValueError("Please select a subtitle language.")
                opts["writesubtitles"] = True
                opts["writeautomaticsub"] = True
                opts["subtitleslangs"] = langs
                opts["postprocessors"].append({
                    "key": "FFmpegSubtitlesConvertor",
                    "format": "srt",
                    "when": "before_dl",
                })
                opts["postprocessors"].append({
                    "key": "FFmpegEmbedSubtitle",
                    "already_have_subtitle": True,
                })

        if merged.get("chk_meta"):
            opts["postprocessors"].append({"key": "FFmpegMetadata"})
        if merged.get("chk_thumb"):
            opts["writethumbnail"] = True
            opts["postprocessors"].append({
                "key": "EmbedThumbnail",
                "already_have_thumbnail": False,
            })
        return opts

    # ── Queue management ──
    def list_items(self) -> list[dict[str, Any]]:
        with self._lock:
            return [copy.deepcopy(it) for it in self._items.values()]

    def enqueue(
        self,
        url: str,
        title: str | None = None,
        duration: Any = None,
        thumbnail_url: str | None = None,
        params: dict[str, Any] | None = None,
        start_immediately: bool = False,
    ) -> dict[str, Any]:
        clean_url = validate_http_url(url)
        cookie_opts = self.resolve_cookie_opts(params)
        cfg = self.config_store.load()
        merged = {**cfg, **{k: v for k, v in (params or {}).items() if v is not None}}
        mode = str(merged.get("format_mode") or "video").lower()
        mode_tag = (
            "IMG" if mode == "thumb" else ("SUB" if mode == "subs" else ("AUD" if mode == "audio" else "VID"))
        )
        default_ext = (
            "jpg" if mode == "thumb" else ("srt" if mode == "subs" else ("mp3" if mode == "audio" else "mp4"))
        )
        ext_tag = str(merged.get("container") or default_ext).upper()
        opts_snapshot = self.build_ydl_opts(merged, cookie_opts)

        item_id = str(uuid.uuid4())[:8]
        item: dict[str, Any] = {
            "id": item_id,
            "url": clean_url,
            "title": (title or clean_url).strip(),
            "duration": duration,
            "thumbnail_url": thumbnail_url,
            "mode_tag": mode_tag,
            "ext_tag": ext_tag,
            "output_path": "",
            "status": STATUS_PENDING,
            "progress": 0,
            "speed": "",
            "eta": "",
            "error_msg": "",
        }
        with self._lock:
            self._items[item_id] = item
            self._item_opts[item_id] = opts_snapshot
            snap = copy.deepcopy(item)

        self._emit("queue_update", snap)
        if start_immediately:
            self._start_item(item_id)
            with self._lock:
                snap = copy.deepcopy(self._items[item_id])
        return snap

    def start_queue(self) -> int:
        started = 0
        with self._lock:
            active = sum(
                1 for it in self._items.values()
                if it["status"] in (STATUS_DOWNLOADING, STATUS_PROCESSING)
            )
            slots = max(0, self.max_concurrent - active)
            pending_ids = [iid for iid, it in self._items.items() if it["status"] == STATUS_PENDING]
        for iid in pending_ids[:slots]:
            if self._start_item(iid):
                started += 1
        return started

    def _start_item(self, item_id: str) -> bool:
        with self._lock:
            item = self._items.get(item_id)
            if not item or item["status"] != STATUS_PENDING:
                return False
            opts = copy.deepcopy(self._item_opts[item_id])
            cancel_ev = threading.Event()
            self._cancel_flags[item_id] = cancel_ev
            item["status"] = STATUS_DOWNLOADING
            item["error_msg"] = ""
            snap = copy.deepcopy(item)

        self._emit("queue_update", snap)
        self._emit_log(item_id, f"[DL] [{snap['mode_tag']}/{snap['ext_tag']}] {snap['title']}")

        t = threading.Thread(
            target=self._run_download,
            args=(item_id, snap["url"], opts, cancel_ev),
            daemon=True,
        )
        with self._lock:
            self._threads[item_id] = t
        t.start()
        return True

    def _run_download(
        self,
        item_id: str,
        url: str,
        opts: dict[str, Any],
        cancel_ev: threading.Event,
    ) -> None:
        output_path = ""
        try:
            save_dir = opts.get("save_dir") or os.path.dirname(opts.get("outtmpl", ""))
            if save_dir:
                os.makedirs(save_dir, exist_ok=True)

            if opts.get("_ktb_thumb_only"):
                if cancel_ev.is_set():
                    raise _DownloadCancelled("Download cancelled.")
                ydl_opts = {
                    "quiet": True,
                    "no_warnings": True,
                    "skip_download": True,
                    **_default_ydl_runtime_opts(),
                }
                if opts.get("cookiesfrombrowser"):
                    ydl_opts["cookiesfrombrowser"] = opts["cookiesfrombrowser"]
                if opts.get("cookiefile"):
                    ydl_opts["cookiefile"] = opts["cookiefile"]
                with self._ydl_factory(ydl_opts) as ydl:
                    info = ydl.extract_info(url, download=False)
                if cancel_ev.is_set():
                    raise _DownloadCancelled("Download cancelled.")
                thumb_url = _pick_best_thumbnail_url(info)
                if not thumb_url:
                    raise RuntimeError("No thumbnail found for this URL.")
                output_path = download_and_save_thumbnail(
                    thumb_url,
                    opts["save_dir"],
                    (info or {}).get("title") or "thumbnail",
                    ext=opts.get("ext", "jpg"),
                    overwrite=opts.get("overwrites", True),
                )
                if cancel_ev.is_set():
                    raise _DownloadCancelled("Download cancelled.")
                self._emit_log(item_id, f"[THUMB] Saved: {output_path}")
            else:
                def hook(d: dict[str, Any]) -> None:
                    nonlocal output_path
                    if cancel_ev.is_set():
                        raise _DownloadCancelled("Download cancelled.")
                    fn = d.get("filename")
                    if fn:
                        output_path = fn
                    st = d.get("status", "")
                    if st == "downloading":
                        total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
                        done = d.get("downloaded_bytes") or 0
                        pct = int(done / total * 100) if total > 0 else 0
                        pct = max(0, min(100, pct))
                        speed_raw = d.get("speed") or 0
                        if speed_raw > 1e6:
                            speed = f"{speed_raw / 1e6:.1f} MB/s"
                        elif speed_raw > 1e3:
                            speed = f"{speed_raw / 1e3:.0f} KB/s"
                        elif speed_raw > 0:
                            speed = f"{speed_raw:.0f} B/s"
                        else:
                            speed = ""
                        eta_val = d.get("eta")
                        eta = f"ETA {int(eta_val)}s" if eta_val is not None else ""
                        with self._lock:
                            it = self._items.get(item_id)
                            if it and it["status"] != STATUS_CANCELLED:
                                it["progress"] = pct
                                it["speed"] = speed
                                it["eta"] = eta
                                it["status"] = STATUS_DOWNLOADING
                                it["output_path"] = output_path
                        self._emit("progress", {"id": item_id, "progress": pct, "speed": speed, "eta": eta, "status": STATUS_DOWNLOADING})
                    elif st == "finished":
                        with self._lock:
                            it = self._items.get(item_id)
                            if it and it["status"] != STATUS_CANCELLED:
                                it["progress"] = 100
                                it["speed"] = ""
                                it["eta"] = ""
                                it["status"] = STATUS_PROCESSING
                                it["output_path"] = output_path
                                snap = copy.deepcopy(it)
                            else:
                                snap = None
                        if snap:
                            self._emit("queue_update", snap)

                def pp_hook(d: dict[str, Any]) -> None:
                    nonlocal output_path
                    if d.get("status") == "finished":
                        info_d = d.get("info_dict") or {}
                        fp = info_d.get("filepath")
                        if not fp:
                            req_subs = info_d.get("requested_subtitles") or {}
                            if isinstance(req_subs, dict):
                                for sub in req_subs.values():
                                    if isinstance(sub, dict) and sub.get("filepath"):
                                        fp = sub["filepath"]
                                        break
                        if fp:
                            output_path = fp

                opts.setdefault("js_runtimes", _default_ydl_runtime_opts()["js_runtimes"])
                opts["progress_hooks"] = [hook]
                opts["postprocessor_hooks"] = [pp_hook]
                opts["logger"] = _YtdlpLogger(self._emit_log, item_id)
                with self._ydl_factory(opts) as ydl:
                    ydl.download([url])
                if not output_path and opts.get("skip_download") and save_dir:
                    output_path = save_dir

            if cancel_ev.is_set():
                raise _DownloadCancelled("Download cancelled.")

            with self._lock:
                it = self._items.get(item_id)
                if it:
                    it["status"] = STATUS_DONE
                    it["progress"] = 100
                    it["speed"] = ""
                    it["eta"] = ""
                    if output_path:
                        it["output_path"] = output_path
                    snap = copy.deepcopy(it)
                else:
                    snap = None
            if snap:
                self._emit("queue_update", snap)
                self._emit_log(item_id, f"[OK] Complete: {snap['title']}")
        except _DownloadCancelled:
            with self._lock:
                it = self._items.get(item_id)
                if it:
                    it["status"] = STATUS_CANCELLED
                    it["progress"] = 0
                    it["speed"] = ""
                    it["eta"] = ""
                    snap = copy.deepcopy(it)
                else:
                    snap = None
            if snap:
                self._emit("queue_update", snap)
                self._emit_log(item_id, f"[ABT] Cancelled: {snap['title']}", level="warn")
        except Exception as exc:
            err = _strip_ansi(str(exc))
            with self._lock:
                it = self._items.get(item_id)
                if it:
                    it["status"] = STATUS_ERROR
                    it["error_msg"] = err
                    it["speed"] = ""
                    it["eta"] = ""
                    snap = copy.deepcopy(it)
                else:
                    snap = None
            if snap:
                self._emit("queue_update", snap)
                self._emit_log(item_id, f"[ERR] {snap['title']}: {err}", level="error")
        finally:
            with self._lock:
                self._threads.pop(item_id, None)
                self._cancel_flags.pop(item_id, None)
            self.start_queue()

    def cancel_item(self, item_id: str) -> dict[str, Any] | None:
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                return None
            ev = self._cancel_flags.get(item_id)
            if ev:
                ev.set()
            if item["status"] in (STATUS_PENDING, STATUS_DOWNLOADING, STATUS_PROCESSING):
                item["status"] = STATUS_CANCELLED
                item["progress"] = 0
                item["speed"] = ""
                item["eta"] = ""
            snap = copy.deepcopy(item)
        self._emit("queue_update", snap)
        self.start_queue()
        return snap

    def stop_all(self) -> int:
        updated: list[dict[str, Any]] = []
        with self._lock:
            for ev in self._cancel_flags.values():
                ev.set()
            for item in self._items.values():
                if item["status"] in (STATUS_PENDING, STATUS_DOWNLOADING, STATUS_PROCESSING):
                    item["status"] = STATUS_CANCELLED
                    item["progress"] = 0
                    item["speed"] = ""
                    item["eta"] = ""
                    updated.append(copy.deepcopy(item))
        for snap in updated:
            self._emit("queue_update", snap)
        if updated:
            self._emit_log("", f"[ABT] Stopped {len(updated)} target(s)", level="warn")
        return len(updated)

    def retry_item(self, item_id: str) -> dict[str, Any] | None:
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                return None
            item["status"] = STATUS_PENDING
            item["progress"] = 0
            item["speed"] = ""
            item["eta"] = ""
            item["error_msg"] = ""
            item["output_path"] = ""
            snap = copy.deepcopy(item)
        self._emit("queue_update", snap)
        self._start_item(item_id)
        with self._lock:
            return copy.deepcopy(self._items.get(item_id))

    def remove_item(self, item_id: str) -> bool:
        with self._lock:
            item = self._items.get(item_id)
            if not item:
                return False
            ev = self._cancel_flags.get(item_id)
            if ev:
                ev.set()
            self._items.pop(item_id, None)
            self._item_opts.pop(item_id, None)
        self._emit("queue_removed", {"id": item_id})
        self.start_queue()
        return True

    def clear_finished(self) -> int:
        removed: list[str] = []
        with self._lock:
            for iid, item in list(self._items.items()):
                if item["status"] in (STATUS_DONE, STATUS_ERROR, STATUS_CANCELLED):
                    self._items.pop(iid, None)
                    self._item_opts.pop(iid, None)
                    removed.append(iid)
        for iid in removed:
            self._emit("queue_removed", {"id": iid})
        return len(removed)

    def wait_all(self, timeout: float = 5.0) -> None:
        """Wait for active download threads (used by tests and graceful shutdown)."""
        import time
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            with self._lock:
                threads = list(self._threads.values())
            if not threads:
                return
            for t in threads:
                remaining = max(0.05, deadline - time.monotonic())
                t.join(timeout=remaining)
