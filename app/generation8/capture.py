"""SMTP over an unnamed local socket pair. No DNS, ports or outbound delivery."""

import smtplib
import socket
from email.message import EmailMessage
from email.parser import BytesParser
from email.policy import default
from threading import Thread


def deliver(body):
    if body["to"] != "diaz@oak.example.test":
        raise ValueError("capture only")
    client, server = socket.socketpair()
    received = []

    def inbox():
        with server, server.makefile("rb") as f:
            server.sendall(b"220 local capture\r\n")
            for line in f:
                cmd = line.split()[0].upper()
                if cmd == b"QUIT":
                    server.sendall(b"221 bye\r\n")
                    return
                if cmd == b"DATA":
                    server.sendall(b"354 enter message\r\n")
                    lines = []
                    for part in f:
                        if part == b".\r\n":
                            break
                        lines.append(part[1:] if part.startswith(b"..") else part)
                    received.append(
                        BytesParser(policy=default).parsebytes(b"".join(lines))
                    )
                server.sendall(b"250 ok\r\n")

    t = Thread(target=inbox, daemon=True)
    t.start()
    m = EmailMessage()
    m["From"] = "dispatch@oak.example.test"
    m["To"] = body["to"]
    m.set_content(body["text"])
    with client, smtplib.SMTP(local_hostname="localhost") as smtp:
        smtp.sock = client
        if smtp.getreply()[0] != 220:
            raise ValueError("capture unavailable")
        smtp.send_message(m)
    t.join()
    if (
        len(received) != 1
        or received[0]["To"] != body["to"]
        or received[0].get_content().strip() != body["text"]
    ):
        raise ValueError("mail mismatch")
    return body
