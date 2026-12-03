"""本地 Web 界面回归：仅回环，表单转写走完整管线。

回环地址在测试护栏中是放行的（不算真实网络），本用例用
http.client 验证 127.0.0.1 上的表单与转写路由。
"""

from __future__ import annotations

import http.client
import threading
import unittest
import urllib.parse
from pathlib import Path

import _bootstrap
from voicetrail.web import make_server


class TestWebUI(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = make_server("127.0.0.1", 0)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def _request(self, method: str, path: str, body: str | None = None) -> tuple[int, str]:
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        headers = {"Content-Type": "application/x-www-form-urlencoded"} if body else {}
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        payload = response.read().decode("utf-8")
        conn.close()
        return response.status, payload

    def test_index_page(self) -> None:
        status, body = self._request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("VoiceTrail", body)
        self.assertIn("127.0.0.1", body)

    def test_transcribe_form(self) -> None:
        fixture = Path(_bootstrap.FIXTURE_DIR) / "dialog_standard_normal_16000.wav"
        body = urllib.parse.urlencode({"path": str(fixture)})
        status, html_body = self._request("POST", "/transcribe", body)
        self.assertEqual(status, 200)
        self.assertIn("转写结果", html_body)
        self.assertIn("SPEAKER_00", html_body)

    def test_missing_file_rejected(self) -> None:
        body = urllib.parse.urlencode({"path": "C:/no/such/file.wav"})
        status, _ = self._request("POST", "/transcribe", body)
        self.assertEqual(status, 400)


if __name__ == "__main__":
    unittest.main()
