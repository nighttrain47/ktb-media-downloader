"""Integration & security tests for server.py (Layer 2 — mocked yt-dlp)."""

from __future__ import annotations

import http.client
import json
import tempfile
import threading
import time
import unittest
from pathlib import Path

import downloader as dl
import server as srv_mod


class _MockYDL:
    delay = 0.05

    def __init__(self, opts: dict):
        self.opts = opts

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def extract_info(self, url: str, download: bool = False):
        if "playlist" in url:
            return {
                "title": "Test Playlist",
                "uploader": "Owner",
                "entries": [
                    {"id": "a1", "title": "Track 1", "url": "https://www.youtube.com/watch?v=a1", "duration": 60},
                    {"id": "a2", "title": "Track 2", "url": "https://www.youtube.com/watch?v=a2", "duration": 90},
                ],
            }
        return {
            "id": "v1",
            "title": "Mock Video",
            "uploader": "Tester",
            "duration": 42,
            "view_count": 100,
            "webpage_url": url,
            "thumbnail": "https://example.com/t.jpg",
            "formats": [{"format_id": "18"}],
        }

    def download(self, urls: list[str]):
        for h in self.opts.get("progress_hooks") or []:
            h({"status": "downloading", "downloaded_bytes": 50, "total_bytes": 100, "speed": 200000, "eta": 1})
        time.sleep(self.delay)
        for h in self.opts.get("progress_hooks") or []:
            h({"status": "finished", "filename": "mock.mp4"})


class TestServerAPI(unittest.TestCase):
    def setUp(self):
        self._td = tempfile.TemporaryDirectory()
        self.root = Path(self._td.name)
        self.web_dir = self.root / "web"
        self.web_dir.mkdir()
        (self.web_dir / "index.html").write_text("<h1>KTB OK</h1>", encoding="utf-8")
        (self.root / "secret.txt").write_text("SECRET", encoding="utf-8")

        store = dl.ConfigStore(self.root / "config.json")
        self.manager = dl.DownloadManager(store, self.root / "cookies", ydl_factory=_MockYDL)
        self.server = srv_mod.create_server(host="127.0.0.1", port=0, manager=self.manager, web_dir=self.web_dir)
        self.port = self.server.server_address[1]
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self._thread.join(timeout=2)
        self._td.cleanup()

    def _req(self, method: str, path: str, body: dict | None = None, headers: dict | None = None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        hdrs = dict(headers or {})
        raw = None
        if body is not None:
            raw = json.dumps(body).encode("utf-8")
            hdrs.setdefault("Content-Type", "application/json")
        conn.request(method, path, body=raw, headers=hdrs)
        resp = conn.getresponse()
        data = resp.read()
        conn.close()
        return resp.status, data

    def test_binds_loopback_only(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        with self.assertRaises(ValueError):
            srv_mod.create_server(host="0.0.0.0", port=0, manager=self.manager, web_dir=self.web_dir)

    def test_health_and_config(self):
        st, raw = self._req("GET", "/api/health")
        self.assertEqual(st, 200)
        data = json.loads(raw)
        self.assertEqual(data["version"], dl.APP_VERSION)
        self.assertIn("env", data)

        st, raw = self._req("POST", "/api/config", {"theme": "dark", "cookies_mode": "browser"})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw)["config"]["theme"], "dark")

        st, raw = self._req("GET", "/api/config")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw)["config"]["cookies_mode"], "browser")

    def test_cookies_upload_validation_and_delete(self):
        valid = "# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t1999999999\tSID\tabc\n"
        st, raw = self._req("POST", "/api/cookies/upload", {"filename": "cookies.txt", "content": valid})
        self.assertEqual(st, 200)
        self.assertTrue(json.loads(raw)["cookie_file"]["present"])
        self.assertEqual(json.loads(raw)["cookie_file"]["count"], 1)

        st, _ = self._req("POST", "/api/cookies/upload", {"filename": "bad.txt", "content": "not cookies"})
        self.assertEqual(st, 400)

        huge = "a" * (srv_mod.MAX_COOKIE_BODY + 10)
        st, _ = self._req("POST", "/api/cookies/upload", {"filename": "big.txt", "content": huge})
        self.assertEqual(st, 413)

        st, raw = self._req("DELETE", "/api/cookies/upload")
        self.assertEqual(st, 200)
        self.assertFalse(json.loads(raw)["cookie_file"]["present"])

    def test_scan_and_url_security(self):
        st, raw = self._req("POST", "/api/scan", {"url": "https://www.youtube.com/watch?v=v1"})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw)["title"], "Mock Video")

        st, raw = self._req("POST", "/api/scan", {"url": "https://www.youtube.com/playlist?list=123"})
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw)["type"], "playlist")

        for bad in ("file:///C:/Windows/win.ini", "javascript:alert(1)"):
            st, _ = self._req("POST", "/api/scan", {"url": bad})
            self.assertEqual(st, 400)

    def test_static_and_security_boundaries(self):
        st, raw = self._req("GET", "/")
        self.assertEqual(st, 200)
        self.assertIn(b"KTB OK", raw)

        st, _ = self._req("GET", "/../secret.txt")
        self.assertIn(st, (403, 404))

        st, _ = self._req("POST", "/api/config", {"theme": "dark"}, headers={"Origin": "https://evil.example"})
        self.assertEqual(st, 403)

    def test_queue_lifecycle_and_sse_stream(self):
        received: list[str] = []
        done_ev = threading.Event()

        def read_sse():
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
            conn.request("GET", "/api/events")
            resp = conn.getresponse()
            buf = ""
            while not done_ev.is_set():
                line = resp.readline().decode("utf-8", errors="replace")
                if not line:
                    break
                buf += line
                if line.startswith("event:"):
                    received.append(line.split(":", 1)[1].strip())
                if "queue_update" in received and "progress" in received and buf.count("done") >= 1:
                    break
            conn.close()

        sse_t = threading.Thread(target=read_sse, daemon=True)
        sse_t.start()
        time.sleep(0.1)

        st, raw = self._req("POST", "/api/queue", {
            "url": "https://www.youtube.com/watch?v=v1",
            "title": "SSE Test",
            "params": {"save_path": str(self.root / "dl")},
            "start_immediately": True,
        })
        self.assertEqual(st, 201)
        item_id = json.loads(raw)["added"][0]["id"]
        self.manager.wait_all(timeout=5.0)
        time.sleep(0.15)
        done_ev.set()
        sse_t.join(timeout=2)

        self.assertIn("snapshot", received)
        self.assertIn("progress", received)
        self.assertIn("queue_update", received)

        # Retry, cancel, clear, delete
        st, _ = self._req("POST", f"/api/queue/{item_id}/retry")
        self.assertEqual(st, 200)
        self.manager.wait_all(timeout=5.0)

        st, raw = self._req("POST", "/api/queue/clear")
        self.assertEqual(st, 200)
        self.assertEqual(json.loads(raw)["cleared"], 1)

        st, raw = self._req("POST", "/api/queue", {"url": "https://www.youtube.com/watch?v=v2"})
        iid2 = json.loads(raw)["added"][0]["id"]
        st, _ = self._req("POST", f"/api/queue/{iid2}/cancel")
        self.assertEqual(st, 200)
        st, _ = self._req("DELETE", f"/api/queue/{iid2}")
        self.assertEqual(st, 200)

    def test_stop_all_endpoint(self):
        orig_delay = _MockYDL.delay
        _MockYDL.delay = 0.25
        try:
            st, _ = self._req("POST", "/api/queue", {
                "items": [{"url": f"https://www.youtube.com/watch?v=s{i}"} for i in range(4)],
                "params": {"save_path": str(self.root / "dl")},
                "start_immediately": True,
            })
            self.assertEqual(st, 201)
            time.sleep(0.05)
            st, raw = self._req("POST", "/api/queue/stop")
            self.assertEqual(st, 200)
            data = json.loads(raw)
            self.assertGreaterEqual(data["stopped"], 2)
            self.manager.wait_all(timeout=5.0)
            items = self.manager.list_items()
            self.assertTrue(all(it["status"] == dl.STATUS_CANCELLED for it in items))
        finally:
            _MockYDL.delay = orig_delay


if __name__ == "__main__":
    unittest.main()
