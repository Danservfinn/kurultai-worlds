import shutil
import sqlite3
import subprocess
import sys

import pytest

from app.generation6.world import Recipe
from ops.gen6.resume import resume
from ops.gen6.runtime import Cell


def test_languages(tmp_path):
    js = shutil.which("node")
    if not js:
        pytest.skip("node required for cross-language test")
    recipe = Recipe(company="kurultai", months=1)

    def attempt(language, checkpoint, crash=None):
        cmd = (
            [js, "fixtures/gen6/client.mjs"]
            if language == "js"
            else [sys.executable, "-I", "-B", "fixtures/gen6/client.py"]
        )
        with subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            bufsize=0,
            env={"HOME": str(tmp_path)},
        ) as proc:
            cell = Cell.__new__(Cell)
            cell.proc = proc
            calls = []

            def exchange(packet):
                if len(calls) == crash:
                    raise InterruptedError
                calls.append(packet)
                return cell.exchange(packet)

            try:
                return resume(recipe, exchange, checkpoint, client_id=language), len(
                    calls
                )
            finally:
                proc.stdin.close()

    expected, count = attempt("py", ":memory:")
    for language in ["py", "js"]:
        checkpoint = tmp_path / language
        with pytest.raises(InterruptedError):
            attempt(language, checkpoint, 7)
        assert attempt(language, checkpoint) == (expected, count - 7)
        assert attempt(language, checkpoint) == (expected, 0)
        with sqlite3.connect(checkpoint) as db:
            db.execute("update commands set answer='{}' where n=2")
        with pytest.raises(ValueError, match="checkpoint corruption"):
            attempt(language, checkpoint)
