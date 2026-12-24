"""Unit tests for downloader.py (Layer 1 — offline)."""

from __future__ import annotations

import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

import downloader as dl


class _FakeYDL:
    """Configurable mock YoutubeDL context manager."""

    info_response: dict | None = None
    active_count = 0
    max_seen_active = 0
    lock = threading.Lock()
    delay = 0.05
    should_fail = False
    fail_msg = "\x1b[0;31mERROR:\x1b[0m mock failure"

    def __init__(self, opts: dict):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def extract_info(self, url: str, download: bool = False):
        if self.should_fail:
            raise RuntimeError(self.fail_msg)
        if self.info_response is not None:
            return self.info_response
        return {
            "id": "abc123",
            "title": "Sample Video",
            "uploader": "TestChannel",
            "duration": 125,
            "view_count": 9000,
            "webpage_url": url,
            "thumbnail": "https://example.com/thumb.jpg",
            "formats": [{"format_id": "18"}, {"format_id": "22"}],
        }

    def download(self, urls: list[str]):
        with _FakeYDL.lock:
            _FakeYDL.active_count += 1
            _FakeYDL.max_seen_active = max(_FakeYDL.max_seen_active, _FakeYDL.active_count)
        try:
            hooks = self.opts.get("progress_hooks") or []
            for h in hooks:
                h({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100, "speed": 1024 * 512, "eta": 2, "filename": "out.mp4"})
            time.sleep(self.delay)
            if self.should_fail:
                raise RuntimeError(self.fail_msg)
            for h in hooks:
                h({"status": "finished", "filename": "out.mp4"})
            for pp in self.opts.get("postprocessor_hooks") or []:
                pp({"status": "finished", "info_dict": {"filepath": "final.mp4"}})
        finally:
            with _FakeYDL.lock:
                _FakeYDL.active_count -= 1


class TestValidatorsAndHelpers(unittest.TestCase):
    def test_validate_http_url(self):
        self.assertEqual(dl.validate_http_url("  https://youtube.com/watch?v=123  "), "https://youtube.com/watch?v=123")
        self.assertEqual(dl.validate_http_url("http://example.com"), "http://example.com")
        for bad in ("", "file:///C:/secret.txt", "javascript:alert(1)", "ftp://example.com/a", "not-a-url"):
            with self.assertRaises(ValueError):
                dl.validate_http_url(bad)

    def test_validate_cookies_content(self):
        valid = (
            "# Netscape HTTP Cookie File\n"
            ".youtube.com\tTRUE\t/\tTRUE\t1999999999\tSID\tabc123\n"
            "#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t1999999999\tHSID\txyz789\n"
        ).encode("utf-8")
        text, count = dl.validate_cookies_content(valid)
        self.assertEqual(count, 2)
        self.assertTrue(text.startswith("# Netscape HTTP Cookie File"))

        with self.assertRaises(ValueError):
            dl.validate_cookies_content(b"")
        with self.assertRaises(ValueError):
            dl.validate_cookies_content(b"abc\x00def")
        with self.assertRaises(ValueError):
            dl.validate_cookies_content(b'{"cookies": []}')
        with self.assertRaises(ValueError):
            dl.validate_cookies_content(b"<html>not cookies</html>")
        with self.assertRaises(ValueError):
            dl.validate_cookies_content(b"x" * (dl.MAX_COOKIE_FILE_BYTES + 1))

    def test_strip_ansi_and_filename_helpers(self):
        self.assertEqual(dl._strip_ansi("\x1b[0;31mERROR:\x1b[0m Boom"), "ERROR: Boom")
        self.assertEqual(dl._sanitize_filename('a<b>c:d"e/f\\g|h?i*j . '), "a_b_c_d_e_f_g_h_i_j")
        self.assertEqual(dl._sanitize_filename(""), "thumbnail")

        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "file.jpg"
            self.assertEqual(dl._unique_filepath(str(p)), str(p))
            p.write_text("x")
            self.assertTrue(dl._unique_filepath(str(p)).endswith("file (1).jpg"))
            (Path(td) / "file (1).jpg").write_text("x")
            self.assertTrue(dl._unique_filepath(str(p)).endswith("file (2).jpg"))

    def test_pick_best_thumbnail_url(self):
        info = {
            "thumbnails": [
                {"url": "https://ex.com/small.webp", "width": 120, "height": 90, "ext": "webp"},
                {"url": "https://ex.com/hd.jpg", "width": 1280, "height": 720, "ext": "jpg"},
                {"url": "file:///local.jpg", "width": 9999, "height": 9999, "ext": "jpg"},
            ]
        }
        self.assertEqual(dl._pick_best_thumbnail_url(info), "https://ex.com/hd.jpg")
        self.assertIsNone(dl._pick_best_thumbnail_url({}))


class TestCookiesAndProfiles(unittest.TestCase):
    def test_build_cookie_opts(self):
        self.assertEqual(dl.build_cookie_opts("none"), {})
        self.assertEqual(dl.build_cookie_opts("browser", "firefox"), {"cookiesfrombrowser": ("firefox",)})
        self.assertEqual(
            dl.build_cookie_opts("browser", "Firefox", "abc.default-release"),
            {"cookiesfrombrowser": ("firefox", "abc.default-release")},
        )
        with tempfile.TemporaryDirectory() as td:
            cf = Path(td) / "cookies.txt"
            cf.write_text("# Netscape HTTP Cookie File\n")
            self.assertEqual(dl.build_cookie_opts("file", cookiefile=str(cf)), {"cookiefile": str(cf)})
            with self.assertRaises(ValueError):
                dl.build_cookie_opts("file", cookiefile=str(Path(td) / "missing.txt"))
        with self.assertRaises(ValueError):
            dl.build_cookie_opts("browser", "safari")
        with self.assertRaises(ValueError):
            dl.build_cookie_opts("invalid")

    def test_discover_browser_profiles_firefox_and_chromium(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            ff = root / "firefox"
            ff.mkdir()
            (ff / "profiles.ini").write_text(
                "[Profile0]\nName=default-release\nPath=Profiles/xyz.default-release\nDefault=1\n\n"
                "[Profile1]\nName=work\nPath=Profiles/123.work\n",
                encoding="utf-8",
            )
            ch = root / "chrome"
            (ch / "Default").mkdir(parents=True)
            (ch / "Profile 1").mkdir()
            (ch / "Profile 2").mkdir()
            (ch / "Local State").write_text(
                json.dumps({
                    "profile": {
                        "info_cache": {
                            "Default": {"name": "Personal"},
                            "Profile 1": {"name": "Work"},
                        }
                    }
                }),
                encoding="utf-8",
            )
            base_dirs = {"firefox": ff, "chrome": ch}
            ff_profs = dl.discover_browser_profiles("firefox", base_dirs=base_dirs)
            self.assertEqual(ff_profs, [
                {"id": "xyz.default-release", "label": "default-release (Default)"},
                {"id": "123.work", "label": "work"},
            ])
            ch_profs = dl.discover_browser_profiles("chrome", base_dirs=base_dirs)
            self.assertEqual([p["id"] for p in ch_profs], ["Default", "Profile 1", "Profile 2"])
            self.assertEqual(ch_profs[0]["label"], "Personal (Default)")


class TestConfigStoreAndManager(unittest.TestCase):
    def test_config_store_roundtrip_and_corrupt_recovery(self):
        with tempfile.TemporaryDirectory() as td:
            cfg_path = Path(td) / "config.json"
            store = dl.ConfigStore(cfg_path)
            defaults = store.load()
            self.assertEqual(defaults["cookies_mode"], "none")
            self.assertEqual(defaults["lang"], "")

            saved = store.save({"cookies_mode": "browser", "cookies_browser": "firefox", "theme": "dark", "lang": "en", "unknown": 1})
            self.assertEqual(saved["cookies_mode"], "browser")
            self.assertEqual(saved["theme"], "dark")
            self.assertEqual(saved["lang"], "en")
            self.assertNotIn("unknown", saved)
            saved_vi = store.save({"lang": "vi"})
            self.assertEqual(saved_vi["lang"], "vi")
            saved_invalid_lang = store.save({"lang": "fr"})
            self.assertEqual(saved_invalid_lang["lang"], "vi")

            cfg_path.write_text("{corrupt json!!!", encoding="utf-8")
            recovered = store.load()
            self.assertEqual(recovered["cookies_mode"], "none")
            self.assertEqual(recovered["lang"], "")

    def test_find_tool_prefers_local_bin(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            bin_dir = root / "bin"
            bin_dir.mkdir()
            fake_exe = bin_dir / "demo_tool.exe"
            fake_exe.write_bytes(b"")
            self.assertEqual(dl._find_tool("demo_tool", app_root=root), str(fake_exe))
            self.assertIsNone(dl._find_tool("nonexistent_tool_xyz_123", app_root=root))

    def test_manager_scan_playlist_and_concurrency(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            store = dl.ConfigStore(root / "config.json")
            _FakeYDL.active_count = 0
            _FakeYDL.max_seen_active = 0
            _FakeYDL.should_fail = False
            _FakeYDL.info_response = None
            _FakeYDL.delay = 0.08
            mgr = dl.DownloadManager(store, root / "cookies", ydl_factory=_FakeYDL, max_concurrent=2)

            # Single video scan
            res = mgr.scan("https://www.youtube.com/watch?v=abc123")
            self.assertEqual(res["type"], "video")
            self.assertEqual(res["formats_count"], 2)

            # Playlist scan
            _FakeYDL.info_response = {
                "title": "My List",
                "uploader": "Ch",
                "entries": [
                    {"id": "1", "title": "First", "url": "1"},
                    {"id": "2", "title": "Second", "url": "https://www.youtube.com/watch?v=2"},
                ],
            }
            pl = mgr.scan("https://www.youtube.com/playlist?list=PL1")
            self.assertEqual(pl["type"], "playlist")
            self.assertEqual(pl["count"], 2)
            self.assertTrue(pl["entries"][0]["url"].startswith("https://"))

            # Enqueue 3 jobs and confirm max concurrency <= 2
            events = mgr.subscribe()
            for i in range(3):
                mgr.enqueue(f"https://example.com/v{i}", title=f"V{i}", params={"save_path": str(root / "dl")})
            mgr.start_queue()
            mgr.wait_all(timeout=5.0)
            self.assertLessEqual(_FakeYDL.max_seen_active, 2)
            items = mgr.list_items()
            self.assertEqual(len(items), 3)
            self.assertTrue(all(it["status"] == dl.STATUS_DONE for it in items))
            self.assertTrue(all(it["output_path"] == "final.mp4" for it in items))

            # Confirm events were emitted
            seen_events = set()
            while not events.empty():
                seen_events.add(events.get_nowait()["event"])
            self.assertIn("progress", seen_events)
            self.assertIn("queue_update", seen_events)

            # Clear finished
            self.assertEqual(mgr.clear_finished(), 3)
            self.assertEqual(mgr.list_items(), [])

    def test_manager_error_retry_cancel_and_cookies(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            store = dl.ConfigStore(root / "config.json")
            _FakeYDL.info_response = None
            _FakeYDL.should_fail = True
            _FakeYDL.delay = 0.02
            mgr = dl.DownloadManager(store, root / "cookies", ydl_factory=_FakeYDL)

            # Cookie file upload & delete
            raw = b"# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t1999999999\tSID\tabc\n"
            st = mgr.save_cookie_file("yt.txt", raw)
            self.assertTrue(st["present"])
            self.assertEqual(st["count"], 1)
            self.assertIn("cookiefile", mgr.resolve_cookie_opts({"cookies_mode": "file"}))

            item = mgr.enqueue("https://example.com/fail", params={"save_path": str(root / "dl")}, start_immediately=True)
            mgr.wait_all(timeout=5.0)
            failed = mgr.list_items()[0]
            self.assertEqual(failed["status"], dl.STATUS_ERROR)
            self.assertNotIn("\x1b[", failed["error_msg"])

            # Retry succeeds once failure clears
            _FakeYDL.should_fail = False
            mgr.retry_item(item["id"])
            mgr.wait_all(timeout=5.0)
            self.assertEqual(mgr.list_items()[0]["status"], dl.STATUS_DONE)

            # Cancel pending item
            p = mgr.enqueue("https://example.com/pending", params={"save_path": str(root / "dl")})
            cancelled = mgr.cancel_item(p["id"])
            self.assertEqual(cancelled["status"], dl.STATUS_CANCELLED)

            self.assertFalse(mgr.delete_cookie_file()["present"])

    def test_manager_stop_all_aborts_active_and_pending(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            store = dl.ConfigStore(root / "config.json")
            _FakeYDL.info_response = None
            _FakeYDL.should_fail = False
            _FakeYDL.delay = 0.25
            mgr = dl.DownloadManager(store, root / "cookies", ydl_factory=_FakeYDL, max_concurrent=2)

            for i in range(5):
                mgr.enqueue(f"https://example.com/pl{i}", title=f"PL{i}", params={"save_path": str(root / "dl")})
            mgr.start_queue()
            time.sleep(0.05)

            stopped = mgr.stop_all()
            mgr.wait_all(timeout=5.0)
            items = mgr.list_items()
            self.assertEqual(stopped, 5)
            self.assertEqual(len(items), 5)
            self.assertTrue(all(it["status"] == dl.STATUS_CANCELLED for it in items))

    def test_subtitles_default_blank_and_srt_mode(self):
        self.assertEqual(dl.SUB_LANG_PRESETS[0], ("", []))
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            store = dl.ConfigStore(root / "config.json")
            self.assertEqual(store.load()["sub_lang_index"], 0)
            mgr = dl.DownloadManager(store, root / "cookies", ydl_factory=_FakeYDL)

            with self.assertRaises(ValueError):
                mgr.build_ydl_opts({"format_mode": "subs", "sub_lang_index": 0}, {})
            with self.assertRaises(ValueError):
                mgr.build_ydl_opts({"format_mode": "video", "chk_subs": True, "sub_lang_index": 0}, {})

            opts = mgr.build_ydl_opts(
                {"format_mode": "subs", "sub_lang_index": 2, "container": "srt", "save_path": str(root)},
                {},
            )
            self.assertTrue(opts["skip_download"])
            self.assertTrue(opts["writesubtitles"])
            self.assertTrue(opts["writeautomaticsub"])
            self.assertEqual(opts["subtitleslangs"], ["vi"])
            self.assertEqual(opts["postprocessors"], [{
                "key": "FFmpegSubtitlesConvertor",
                "format": "srt",
                "when": "before_dl",
            }])


if __name__ == "__main__":
    unittest.main()
