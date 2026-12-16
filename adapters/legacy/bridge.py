"""Local-only broker. Inputs to the common model come from actual client requests."""

import sys, subprocess, threading, json, hashlib, time
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


def js(x):
    return json.dumps(x, separators=(",", ":"), ensure_ascii=False)


def sha(x):
    return hashlib.sha256(js(x).encode()).hexdigest()


def plain(x):
    if type(x) == str:
        return x
    if not x:
        return ""
    return "\n".join(p["text"] for p in x if p.get("type") == "text")


def respond(lang, out, u, stream):
    i = u["prompt_tokens"]
    o = u["completion_tokens"]
    if lang == "ClaudeCode":
        init = {
            "type": "message",
            "id": "msg_local",
            "model": "gpt-6.3-astra",
            "role": "assistant",
            "content": [],
            "stop_reason": None,
            "stop_sequence": None,
            "usage": {
                "input_tokens": i,
                "output_tokens": 0,
                "cache_creation_input_tokens": 0,
                "cache_read_input_tokens": 0,
            },
        }
        if stream:
            items = [
                dict(type="message_start", message=init),
                dict(
                    type="content_block_start",
                    index=0,
                    content_block=dict(type="text", text=""),
                ),
                dict(
                    type="content_block_delta",
                    index=0,
                    delta=dict(type="text_delta", text=out),
                ),
                dict(type="content_block_stop", index=0),
                dict(
                    type="message_delta",
                    delta=dict(stop_reason="end_turn", stop_sequence=None),
                    usage=dict(output_tokens=o),
                ),
                dict(type="message_stop"),
            ]
            return "".join(
                "event: " + x["type"] + "\ndata: " + js(x) + "\n\n" for x in items
            )
        init.update(content=[dict(type="text", text=out)], stop_reason="end_turn")
        init["usage"]["output_tokens"] = o
        return js(init)
    hdr = dict(
        id="chatcmpl-local",
        object="chat.completion.chunk" if stream else "chat.completion",
        created=int(time.time()),
        model="gpt-6.3-astra",
    )
    message = dict(role="assistant", content=out)
    if stream:
        parts = [
            dict(**hdr, choices=[dict(index=0, delta=message, finish_reason=None)]),
            dict(
                **hdr, choices=[dict(index=0, delta={}, finish_reason="stop")], usage=u
            ),
        ]
        return "".join("data: " + js(x) + "\n\n" for x in parts) + "data: [DONE]\n\n"
    return js(
        dict(
            **hdr,
            choices=[dict(index=0, message=message, finish_reason="stop")],
            usage=u,
        )
    )


def invoke(name, paths, home, instruction, task, schema, backend, smoke=False):
    class Link(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_POST(self):
            try:
                size = int(self.headers["Content-Length"])
                if not 0 < size < 250000:
                    raise ValueError("frame size")
                body = json.loads(self.rfile.read(size))
                route = self.path.split("?")[0]
                if route != (
                    "/v1/messages" if name == "ClaudeCode" else "/v1/chat/completions"
                ):
                    if route != "/api/show":
                        print("unexpected path", route, file=sys.stderr)
                    return self.send_error(400)
                prompt = plain(body.get("system"))
                msgs = ([dict(role="system", content=prompt)] if prompt else []) + [
                    dict(role=m["role"], content=plain(m["content"]))
                    for m in body["messages"]
                ]
                if smoke:
                    print(
                        "transport",
                        name,
                        [
                            (m["role"], len(m["content"]), m["content"][:70])
                            for m in msgs
                        ],
                        len(body.get("tools") or []),
                        file=sys.stderr,
                    )
                if not (
                    len(task) > 0
                    and task in msgs[-1]["content"]
                    and not body.get("tools")
                ):
                    raise ValueError("unexpected client request")
                with lock:
                    if receipt:
                        return self.send_error(400)
                    receipt.update(
                        request=sha(msgs),
                        system_chars=sum(
                            len(m["content"]) for m in msgs if m["role"] == "system"
                        ),
                    )
                try:
                    answer, usage = backend(msgs)
                except Exception as failure:
                    receipt["failure"] = failure
                    raise
                receipt.update(answer=answer, usage=usage)
                stream = body.get("stream", False)
                data = respond(name, answer, usage, stream).encode()
                self.send_response(200)
                self.send_header(
                    "Content-Type",
                    "text/event-stream" if stream else "application/json",
                )
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception as e:
                print("exchange failed", str(e)[:350], file=sys.stderr)
                self.send_error(400)

    receipt = {}
    lock = threading.Lock()
    with ThreadingHTTPServer(("127.0.0.1", 0), Link) as server:
        thread = threading.Thread(
            target=server.serve_forever, args=(0.05,), daemon=True
        )
        thread.start()
        host = "http://127.0.0.1:" + str(server.server_port)
        env = {
            "PATH": "/usr/bin:/bin:/usr/sbin",
            "HOME": str(home),
            "TMPDIR": str(home) + "/",
            "LANG": "en_US.UTF-8",
            "NO_PROXY": "*",
            "HERMES_HOME": str(home / "hermes"),
            "HERMES_INSTALL_STATE_DIR": str(home / "pm"),
        }
        if name == "ClaudeCode":
            env.update(
                ANTHROPIC_BASE_URL=host,
                ANTHROPIC_API_KEY="local-only",
                CLAUDE_CODE_TMPDIR=str(home),
                CLAUDE_CONFIG_DIR=str(home / "claude"),
                CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
                DISABLE_AUTOUPDATER="1",
                DISABLE_TELEMETRY="1",
            )
            argv = [
                paths["claude"],
                "--bare",
                "--print",
                "--output-format",
                "json",
                "--model",
                "gpt-6.3-astra",
                "--no-session-persistence",
                "--strict-mcp-config",
                "--tools",
                "",
                "--system-prompt",
                instruction,
            ]
            allowed = [paths["claude"]]
        else:
            argv = [
                paths["python"],
                "-IB",
                str(Path(__file__).with_name("hermes_entry.py").resolve()),
                paths["hermes"],
                host,
                instruction,
            ]
            allowed = [
                paths["hermes"],
                str(Path(paths["python"]).parents[1]),
                str(Path(paths["python"]).resolve().parents[1]),
            ]
        public = str(Path(__file__).with_name("hermes_entry.py").resolve())
        sb = """(version 1)(allow default)
(deny network*)(allow network-outbound (remote ip "localhost:%d"))
(deny file-read* (subpath "/Users") (subpath "/Volumes") (subpath "/private/tmp") (subpath "/private/var/folders"))
(allow file-read* (subpath "%s") (literal "%s") %s)
(deny file-write*)(allow file-write* (subpath "%s") (literal "/dev/null") (literal "/dev/tty"))""" % (
            server.server_port,
            home,
            public,
            " ".join("(subpath " + js(a) + ")" for a in allowed),
            home,
        )
        try:
            p = subprocess.run(
                ["/usr/bin/sandbox-exec", "-p", sb, *argv],
                text=True,
                capture_output=True,
                env=env,
                cwd=home,
                timeout=160,
                input=task,
            )
            if "failure" in receipt:
                raise receipt["failure"]
            if p.returncode or "answer" not in receipt:
                raise RuntimeError(str((p.returncode, p.stdout[:170], p.stderr[-690:])))
            txt = json.loads(p.stdout)["result"]
            if json.loads(txt) != json.loads(receipt["answer"]):
                raise ValueError("harness changed decision")
            return json.loads(txt), receipt
        finally:
            server.shutdown()
            thread.join()


def paths():
    h = Path.home()
    root = h / ".hermes"
    state = next((root / "installs").glob("*/facts.json"))
    hp = (
        json.loads(state.read_text())["packages"]["venv"]["environment"] + "/bin/python"
    )
    return dict(
        claude=str((h / ".local/bin/claude").resolve()),
        hermes=str(root / "hermes-agent"),
        python=hp,
    )
