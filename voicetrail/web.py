"""可选极简本地 Web 界面：仅绑定 127.0.0.1，供单机自查结果。

音频不出本机；表单只接受本机文件路径，不做任何上传外发。
"""

from __future__ import annotations

import html
import json
import tempfile
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .pipeline import run_pipeline
from .stats import analyze_jsonl, render_summary_zh

DEFAULT_HOST = "127.0.0.1"

PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><title>VoiceTrail 本地界面</title></head>
<body>
<h1>VoiceTrail 语音消息转写（本机离线）</h1>
<form method="post" action="/transcribe">
<label>音频文件本机路径（silk / amr / wav）：<input name="path" size="60"></label>
<button type="submit">开始转写</button>
</form>
<p>音频不出本机；页面仅监听 127.0.0.1。</p>
</body></html>"""


def _result_page(stats: dict, jsonl_path: Path) -> str:
    rows = []
    with open(jsonl_path, encoding="utf-8") as fh:
        for line in fh:
            rec = json.loads(line)
            rows.append(
                f"<tr><td>{html.escape(str(rec['start']))}</td>"
                f"<td>{html.escape(str(rec['end']))}</td>"
                f"<td>{html.escape(rec['speaker'])}</td>"
                f"<td>{html.escape(rec['text'])}</td></tr>"
            )
    summary = html.escape(render_summary_zh(stats))
    return (
        '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
        "<title>转写结果</title></head><body>"
        f"<h1>转写结果</h1><pre>{summary}</pre>"
        '<table border="1"><tr><th>开始</th><th>结束</th><th>说话人</th><th>文本</th></tr>'
        + "".join(rows)
        + '</table><p><a href="/">返回</a></p></body></html>'
    )


class LocalUIHandler(BaseHTTPRequestHandler):
    """仅两个路由：GET 表单页，POST 本机路径触发的转写。"""

    def do_GET(self) -> None:
        self._send(200, PAGE)

    def do_POST(self) -> None:
        if self.path != "/transcribe":
            self._send(404, "<p>未知路由</p>")
            return
        length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(length).decode("utf-8")
        form = urllib.parse.parse_qs(body)
        raw_path = form.get("path", [""])[0].strip()
        input_path = Path(raw_path)
        if not raw_path or not input_path.is_file():
            self._send(400, "<p>文件不存在，请核对本机路径。</p>")
            return
        with tempfile.TemporaryDirectory(prefix="voicetrail_web_") as tmp:
            out_path = Path(tmp) / "transcript.jsonl"
            try:
                run_pipeline(input_path, out_path)
            except Exception as exc:
                self._send(500, f"<p>转写失败：{html.escape(str(exc))}</p>")
                return
            stats = analyze_jsonl(out_path)
            self._send(200, _result_page(stats, out_path))

    def _send(self, status: int, body: str) -> None:
        payload = body.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def log_message(self, _fmt, *args) -> None:
        # 保持安静：访问日志可能带路径等信息，不落盘。
        return


def make_server(host: str = DEFAULT_HOST, port: int = 8000) -> ThreadingHTTPServer:
    """创建服务器实例；host 缺省只绑 127.0.0.1。"""
    return ThreadingHTTPServer((host, port), LocalUIHandler)


def serve(host: str = DEFAULT_HOST, port: int = 8000) -> None:
    """启动本地界面（阻塞），Ctrl+C 退出。"""
    server = make_server(host, port)
    print(f"VoiceTrail 本地界面已启动：http://{host}:{server.server_address[1]}（仅本机可访问）")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
