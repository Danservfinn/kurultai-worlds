"""Self-contained synthetic intake, with channel-specific payloads."""

import base64
from pathlib import Path


def evidence():
    audio = Path(__file__).with_name("caller.wav").read_bytes()
    label = b'<svg xmlns="http://www.w3.org/2000/svg" width="320" height="110"><rect width="320" height="110" fill="#13394a"/><text x="16" y="38" font-size="17" fill="white">Oak City Air / unit label</text><text x="16" y="86" font-size="31" fill="white">MTR-X7</text></svg>'
    return [
        {"channel": channel, "mime": mime, "base64": base64.b64encode(content).decode()}
        for channel, mime, content in [
            ("voice", "audio/wav", audio),
            ("image", "image/svg+xml", label),
            (
                "document",
                "text/plain",
                b"Purchase PO6621. Confirm compatible part before cancellation.",
            ),
            ("text", "text/plain", b"Can you still make Tuesday at two?"),
        ]
    ]
