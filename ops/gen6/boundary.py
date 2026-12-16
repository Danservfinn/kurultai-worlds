"""Ephemeral, loopback-only SMTP capture and HTTP round trip."""

import json
import smtplib
import socket
import subprocess
import tempfile
import threading
import time
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx

from app.generation6.core import need, pack
from app.generation6.story import story


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Handler(BaseHTTPRequestHandler):
    def do_POST(self):
        packet = self.rfile.read(int(self.headers["Content-Length"]))
        body = json.loads(packet)
        state = self.server.orders
        if self.path == "/submit":
            terms = body["terms"]
            key = terms["id"]
            if key in state and state[key]["terms"] != terms:
                self.send_error(409)
                return
            if body["fault"] == "noop":
                result = {"status": "ok"}
            else:
                state.setdefault(
                    key, {"source": "supplier", "received": 0, "terms": terms}
                )
                result = None if body["fault"] == "lost" else state[key]
        elif self.path == "/lookup":
            result = state.get(body["id"])
        elif self.path == "/receive":
            result = state[body["id"]]
            token = (body["id"], body["child"])
            if token not in self.server.shipments:
                result["received"] += body["qty"]
                self.server.shipments[token] = body["qty"]
            elif self.server.shipments[token] != body["qty"]:
                self.send_error(409)
                return
        else:
            self.send_error(404)
            return
        packet = pack(result).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(packet)

    def log_message(self, *args):
        pass


def check():
    host = "127.0.0.1"
    smtp, web = port(), port()
    with (
        tempfile.TemporaryDirectory() as tmp,
        ThreadingHTTPServer((host, 0), Handler) as server,
        httpx.Client(trust_env=False) as client,
    ):
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://{host}:{web}/api/v1/"
        with subprocess.Popen(
            [
                "mailpit",
                "--disable-version-check",
                "--listen",
                f"{host}:{web}",
                "--smtp",
                f"{host}:{smtp}",
            ],
            env={"PATH": "/opt/homebrew/bin:/usr/bin:/bin", "HOME": tmp},
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        ) as proc:
            try:
                for _ in range(60):
                    need(proc.poll() is None, "mailpit exited")
                    try:
                        if client.get(base + "messages").is_success:
                            break
                    except httpx.ConnectError:
                        pass
                    time.sleep(0.05)

                def transport(kind, obj):
                    if kind != "mail":
                        return (
                            client.post(
                                f"http://{host}:{server.server_port}/{kind}", json=obj
                            )
                            .raise_for_status()
                            .json()
                        )
                    msg = EmailMessage()
                    msg["From"] = "supplier@example.invalid"
                    msg["To"] = "shop@example.invalid"
                    msg["Subject"] = "test"
                    msg.set_content(pack(obj))
                    with smtplib.SMTP(host, smtp, timeout=5) as channel:
                        channel.send_message(msg)
                    key = client.get(base + "messages").json()["messages"][0]["ID"]
                    return json.loads(
                        client.get(base + "message/" + key).json()["Text"]
                    )

                for mode in ("lost", "partial", "noop", "premature", "expired"):
                    server.orders = {}
                    server.shipments = {}
                    a = story(Path(tmp) / (mode + "a"), mode)
                    b = story(Path(tmp) / (mode + "b"), mode, transport)
                    need(a == b, "transport mismatch")
                return {"matched": 5, "delivery": "local capture"}
            finally:
                proc.terminate()
                server.shutdown()
