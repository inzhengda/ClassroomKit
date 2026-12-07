#!/usr/bin/env python3
"""嘉游助手 · 课堂全员作答本地服务（2026-12-08）

作用：
1. 本地托管教师端 index.html 与学生端 student.html（http://127.0.0.1:8788）
2. 提供全员作答接口：教师发布题目 → 学生手机连同一 WiFi 作答 → 教师端实时正确率

用法：在 classroom 文件夹里运行  python3 server.py
教师浏览器打开 http://127.0.0.1:8788 ，把提示的学生端地址告诉学生（同一局域网）。
监听 0.0.0.0 以便局域网内学生手机访问；仅教室局域网使用，勿暴露公网。
零第三方依赖，Python3 标准库。作答数据存内存，重启即清空（课堂临时数据）。
"""
import json
import os
import re
import socket
import threading
import urllib.parse
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

PORT = 8788
ROOT = os.path.dirname(os.path.abspath(__file__))

_lock = threading.Lock()
_session = None  # {id, question, open, answers:{name:{answer,correct,ts}}}
_seq = 0


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return "127.0.0.1"


def norm(ans):
    """规范化答案：去空格/标点、转大写；多选按字母排序便于比较。"""
    if ans is None:
        return ""
    s = re.sub(r"[\s、，,\.。;；]+", "", str(ans)).upper()
    return "".join(sorted(s)) if len(s) > 1 and s.isalpha() else s


def grade(question, answer):
    qtype = question.get("type", "single")
    if qtype == "subjective":
        return bool(str(answer).strip())  # 主观题按参与计
    ref = question.get("answer") or question.get("refAnswer") or ""
    if not ref:
        return None
    return norm(answer) == norm(ref)


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _json(self, code, obj):
        data = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/ping":
            ip = lan_ip()
            self._json(200, {"ok": True, "service": "classroom-live",
                             "studentUrl": f"http://{ip}:{PORT}/student.html"})
            return
        if path == "/api/question":
            with _lock:
                if not _session or not _session["open"]:
                    self._json(200, {"ok": True, "open": False, "question": None})
                else:
                    q = _session["question"]
                    # 学生端不下发答案
                    safe = {k: v for k, v in q.items() if k not in ("answer", "refAnswer", "analysis")}
                    self._json(200, {"ok": True, "open": True, "question": safe,
                                     "sessionId": _session["id"]})
            return
        if path == "/api/stats":
            with _lock:
                if not _session:
                    self._json(200, {"ok": True, "session": None, "answers": []})
                    return
                answers = [{"name": n, "answer": a["answer"], "correct": a["correct"]}
                           for n, a in _session["answers"].items()]
                self._json(200, {"ok": True,
                                 "session": {"question": _session["question"], "open": _session["open"]},
                                 "answers": answers})
            return
        if path in ("/", "/index.html"):
            self.path = "/index.html"
        super().do_GET()

    def do_POST(self):
        global _session, _seq
        path = urllib.parse.urlparse(self.path).path
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw or b"{}")
        except Exception:
            payload = {}

        if path == "/api/push":
            q = payload.get("question")
            if not q or not q.get("content"):
                self._json(400, {"ok": False, "error": "缺少题目"})
                return
            with _lock:
                _seq += 1
                _session = {"id": _seq, "question": q, "open": True, "answers": {}}
            self._json(200, {"ok": True, "sessionId": _seq})
            return

        if path == "/api/close":
            with _lock:
                if _session:
                    _session["open"] = False
            self._json(200, {"ok": True})
            return

        if path == "/api/answer":
            name = str(payload.get("name", "")).strip()
            answer = payload.get("answer", "")
            if not name:
                self._json(400, {"ok": False, "error": "请填写姓名"})
                return
            with _lock:
                if not _session or not _session["open"]:
                    self._json(200, {"ok": False, "error": "当前没有进行中的题目"})
                    return
                correct = grade(_session["question"], answer)
                _session["answers"][name] = {"answer": str(answer), "correct": correct,
                                             "ts": __import__("time").time()}
            self._json(200, {"ok": True, "correct": correct})
            return

        self.send_error(404)

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    ThreadingHTTPServer.allow_reuse_address = True
    ip = lan_ip()
    with ThreadingHTTPServer(("0.0.0.0", PORT), Handler) as httpd:
        print("=" * 56)
        print("嘉游助手 · 全员作答本地服务已启动")
        print(f"  教师端：http://127.0.0.1:{PORT}")
        print(f"  学生端：http://{ip}:{PORT}/student.html  （同一 WiFi 手机访问）")
        print("=" * 56)
        print("Ctrl+C 停止。作答数据存内存，重启清空。")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\n已停止")