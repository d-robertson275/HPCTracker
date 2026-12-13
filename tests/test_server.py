"""Tests for server.py: the file helpers and the local HTTP API."""

import http.client
import json
import socket
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import server  # noqa: E402


class BlobPathTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        patcher = mock.patch.object(server, "PHOTOS", Path(self._tmp.name) / "photos")
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_accepts_generated_names(self):
        for name in ("2026-10_main_before_abc.jpg", "thumbs/2026-10_main_before_abc.jpg", "a"):
            self.assertIsNotNone(server.blob_path(name), name)

    def test_refuses_path_tricks(self):
        for name in ("../data.json", "..\\..\\Windows", "thumbs/../../x", "/etc/passwd",
                     "a/b.jpg", ".hidden", "", "x" * 200, "has space.jpg"):
            self.assertIsNone(server.blob_path(name), name)

    def test_stays_inside_photos_folder(self):
        path = server.blob_path("thumbs/x.jpg")
        self.assertIn(server.PHOTOS.resolve(), path.parents)


class AtomicWriteTests(unittest.TestCase):
    def test_writes_creates_folders_and_leaves_no_temp_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "deep" / "er" / "file.bin"
            server.atomic_write(target, b"hello")
            self.assertEqual(target.read_bytes(), b"hello")
            self.assertEqual([p.name for p in target.parent.iterdir()], ["file.bin"])

    def test_replaces_existing_content(self):
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "data.json"
            server.atomic_write(target, b"old")
            server.atomic_write(target, b"new")
            self.assertEqual(target.read_bytes(), b"new")


class ApiTests(unittest.TestCase):
    """Runs the real handler on a free port, against a throwaway folder."""

    @classmethod
    def setUpClass(cls):
        cls._tmp = tempfile.TemporaryDirectory()
        root = Path(cls._tmp.name)
        (root / server.APP_PAGE).write_text("<!doctype html><title>t</title>", encoding="utf-8")
        cls._patches = [
            mock.patch.object(server, "ROOT", root),
            mock.patch.object(server, "DATA", root / "data.json"),
            mock.patch.object(server, "PHOTOS", root / "photos"),
        ]
        for p in cls._patches:
            p.start()
        quiet = mock.patch.object(server.Handler, "log_message", lambda *a, **k: None)
        quiet.start()
        cls._patches.append(quiet)
        cls.httpd = ThreadingHTTPServer((server.HOST, 0), server.Handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.thread.join(timeout=5)
        for p in cls._patches:
            p.stop()
        cls._tmp.cleanup()

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection(server.HOST, self.port, timeout=10)
        try:
            conn.request(method, path, body=body, headers=headers or {})
            resp = conn.getresponse()
            return resp.status, resp.read(), resp
        finally:
            conn.close()

    def json_request(self, method, path, **kw):
        status, data, _ = self.request(method, path, **kw)
        return status, json.loads(data) if data else None

    def test_ping_identifies_the_tracker(self):
        status, info = self.json_request("GET", "/api/ping")
        self.assertEqual(status, 200)
        self.assertEqual(info["app"], "hpc-tracker")
        self.assertEqual(Path(info["root"]), server.ROOT)

    def test_root_redirects_to_the_app_page(self):
        status, _, resp = self.request("GET", "/")
        self.assertEqual(status, 302)
        self.assertEqual(resp.getheader("Location"), "/" + server.APP_PAGE)

    def test_app_page_is_served_and_revalidated(self):
        status, body, resp = self.request("GET", "/" + server.APP_PAGE)
        self.assertEqual(status, 200)
        self.assertIn(b"<title>t</title>", body)
        self.assertEqual(resp.getheader("Cache-Control"), "no-cache")

    def test_doc_round_trip(self):
        doc = {"version": 4, "settings": {}, "months": {}, "photos": [], "backlog": []}
        status, _ = self.json_request("PUT", "/api/doc", body=json.dumps(doc).encode())
        self.assertEqual(status, 200)
        status, got = self.json_request("GET", "/api/doc")
        self.assertEqual((status, got), (200, doc))

    def test_doc_rejects_invalid_json(self):
        status, _ = self.json_request("PUT", "/api/doc", body=b"{not json")
        self.assertEqual(status, 400)

    def test_blob_put_list_get_delete(self):
        name = "2026-10_main_before_test.jpg"
        status, _ = self.json_request("PUT", "/api/blob/" + name, body=b"\xff\xd8photo")
        self.assertEqual(status, 200)

        status, names = self.json_request("GET", "/api/blobs")
        self.assertEqual(status, 200)
        self.assertIn(name, names)

        status, data, resp = self.request("GET", "/api/blob/" + name)
        self.assertEqual((status, data), (200, b"\xff\xd8photo"))
        self.assertEqual(resp.getheader("Content-Type"), "image/jpeg")

        status, _ = self.json_request("DELETE", "/api/blob/" + name)
        self.assertEqual(status, 200)
        status, _ = self.json_request("GET", "/api/blob/" + name)
        self.assertEqual(status, 404)

    def test_thumbnail_names_are_allowed(self):
        status, _ = self.json_request("PUT", "/api/blob/thumbs/t.jpg", body=b"x")
        self.assertEqual(status, 200)
        status, data, _ = self.request("GET", "/api/blob/thumbs/t.jpg")
        self.assertEqual((status, data), (200, b"x"))

    def test_bad_photo_names_are_refused(self):
        for name in ("..%2Fdata.json", "..%5C..%5Cx", "a%2Fb.jpg"):
            status, _ = self.json_request("PUT", "/api/blob/" + name, body=b"x")
            self.assertEqual(status, 400, name)
        self.assertFalse((server.ROOT / "data.json.evil").exists())

    def test_unknown_endpoints_are_404(self):
        for method in ("GET", "PUT", "DELETE", "POST"):
            status, _ = self.json_request(method, "/api/nope", body=b"" if method != "GET" else None)
            self.assertEqual(status, 404, method)

    def test_foreign_host_header_is_forbidden(self):
        # A web page elsewhere pointing its own domain at 127.0.0.1 must not get in.
        status, _ = self.json_request("GET", "/api/doc", headers={"Host": "evil.example.com"})
        self.assertEqual(status, 403)

    def test_foreign_origin_cannot_write(self):
        status, _ = self.json_request("PUT", "/api/doc", body=b"{}",
                                      headers={"Origin": "https://evil.example.com"})
        self.assertEqual(status, 403)

    def test_local_origin_can_write(self):
        status, _ = self.json_request("PUT", "/api/doc", body=b"{}",
                                      headers={"Origin": "http://localhost:8787"})
        self.assertEqual(status, 200)

    def test_oversized_upload_is_refused(self):
        # The server answers 413 from the headers alone and doesn't read the body
        # (it is too big to be worth draining), so send headers only, over a raw socket.
        with mock.patch.object(server, "MAX_BODY", 4):
            with socket.create_connection((server.HOST, self.port), timeout=10) as s:
                s.sendall(b"PUT /api/blob/big.jpg HTTP/1.1\r\nHost: 127.0.0.1\r\n"
                          b"Content-Length: 99\r\n\r\n")
                reply = s.recv(4096)
        self.assertTrue(reply.startswith(b"HTTP/1.0 413") or reply.startswith(b"HTTP/1.1 413"), reply[:40])


class PortTests(unittest.TestCase):
    def test_free_port_returns_a_bindable_port_near_preferred(self):
        port = server.free_port(38787)
        self.assertGreaterEqual(port, 38787)
        self.assertLess(port, 38787 + 20)

    def test_already_running_is_false_when_nothing_listens(self):
        self.assertFalse(server.already_running(port=1))


if __name__ == "__main__":
    unittest.main()
