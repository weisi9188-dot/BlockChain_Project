"""E 组接口。仅限可信局域网实验，内存中只保存最近一次成功发布的数据。"""
import base64
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import secrets
from threading import Thread
from time import sleep
from http.client import HTTPConnection, HTTPException
from urllib.error import HTTPError
from urllib.parse import urlsplit

from .topology import COLUMNS, holders, PEERS
from .verify import block_id, valid_column


def request(url, data=None, timeout=2, delay=0):
    headers = {"X-Lab-Delay": str(delay)}
    if data is not None:
        headers["X-Lab-Key"] = os.environ.get("PEERDAS_KEY", "")
        headers["Content-Type"] = "application/json"
    parts = urlsplit(url)
    conn = HTTPConnection(parts.hostname, parts.port, timeout=timeout)
    try:
        conn.request("PUT" if data is not None else "GET", parts.path, data, headers)
        response = conn.getresponse()
        if response.status != 200:
            raise HTTPError(url, response.status, response.reason, response.headers, response)
        return response.read()
    except HTTPException as exc:
        raise OSError(str(exc)) from exc
    finally:
        conn.close()


class Store(ThreadingHTTPServer):
    request_queue_size = 64
    daemon_threads = True

    def __init__(self, peer, host, port):
        if peer not in PEERS:
            raise ValueError("unknown peer")
        self.key = os.environ.get("PEERDAS_KEY", "")
        if host != "127.0.0.1" and not self.key:
            raise ValueError("set PEERDAS_KEY before enabling a LAN listener")
        self.peer = peer
        self.snapshot = (None, {})
        super().__init__((host, port), Handler)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, obj, status=200):
        binary = isinstance(obj, bytes)
        body = obj if binary else json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/octet-stream" if binary else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_PUT(self):
        if self.path != "/block":
            return self.reply({}, 404)
        key = self.headers.get("X-Lab-Key", "")
        if not secrets.compare_digest(key.encode(), self.server.key.encode()):
            return self.reply({"error": "bad lab key"}, 403)
        try:
            length = int(self.headers.get("Content-Length", "0"))
            if not 0 < length <= 2_000_000:
                raise ValueError
            packet = json.loads(self.rfile.read(length))
            manifest = packet["manifest"]
            if (manifest["block_id"] != block_id(manifest)
                    or len(manifest["digests"]) != COLUMNS or not 1 <= manifest["blobs"] <= 6):
                raise ValueError
            expected = {i for i in range(COLUMNS) if self.server.peer in holders(i)}
            if set(packet["columns"]) != {str(i) for i in expected}:
                raise ValueError
            data = {i: base64.b64decode(packet["columns"][str(i)], validate=True) for i in expected}
            if not all(valid_column(manifest, i, b) for i, b in data.items()):
                raise ValueError
        except (TypeError, KeyError, ValueError, IndexError):
            return self.reply({"error": "invalid block packet"}, 400)
        self.server.snapshot = (manifest, data)
        self.reply({"peer": self.server.peer, "block_id": manifest["block_id"], "count": len(data)})

    def do_GET(self):
        manifest, data = self.server.snapshot
        if self.path == "/health":
            return self.reply({"peer": self.server.peer, "count": len(data),
                               "block_id": manifest and manifest["block_id"]})
        if not manifest:
            return self.reply({"error": "publish first"}, 503)
        if self.path == "/manifest":
            return self.reply(manifest)
        try:
            _, name, root, col = self.path.split("/")
            delay = int(self.headers.get("X-Lab-Delay", "0"))
            col = int(col)
        except ValueError:
            return self.reply({}, 400)
        if name != "column" or root != manifest["block_id"] or col not in data:
            return self.reply({}, 404)
        sleep(max(0, min(delay, 350)) / 1000)
        self.reply(data[col])


@contextmanager
def local_stores():
    stores = []
    try:
        for peer in PEERS:
            server = Store(peer, "127.0.0.1", 0)
            Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
            stores.append(server)
        yield {s.peer: f"http://127.0.0.1:{s.server_port}" for s in stores}
    finally:
        for server in stores:
            server.shutdown()
            server.server_close()
