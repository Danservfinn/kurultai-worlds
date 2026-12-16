"""Run this snapshot's local fidelity fallback with ephemeral loopback ports."""

import re
import shutil
import socket
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory


def main():
    here = Path(__file__).resolve().parents[2]
    with TemporaryDirectory(dir="/private/tmp") as temp:
        stage = Path(temp) / "isolated"
        stage.mkdir()
        for name in ("app", "tests", "ops", "migrations", "docs", "policy", "runtime"):
            shutil.copytree(
                here / name,
                stage / name,
                ignore=shutil.ignore_patterns("__pycache__", ".env*", "*.key", "*.pem"),
            )
        for name in (
            "alembic.ini",
            "pyproject.toml",
            "local_fidelity.py",
            "IMPLEMENTATION.md",
            "Makefile",
            "README.md",
            "AGENTS.md",
            "compose.test.yaml",
        ):
            shutil.copyfile(here / name, stage / name)
        with ExitStack() as stack:
            ports = {}
            for port in (8080, 8091, 8092, 8095):
                sock = stack.enter_context(socket.socket())
                sock.bind(("127.0.0.1", 0))
                ports[str(port)] = str(sock.getsockname()[1])
            for name in ("tests/support.py", "local_fidelity.py"):
                path = stage / name
                content = path.read_text()
                assert all(old in content for old in ports)
                content = re.sub(
                    r"\b(?:8080|8091|8092|8095)\b",
                    lambda match: ports[match[0]],
                    content,
                )
                path.write_text(content)
        return subprocess.call([sys.executable, "-B", "local_fidelity.py"], cwd=stage)


if __name__ == "__main__":
    raise SystemExit(main())
