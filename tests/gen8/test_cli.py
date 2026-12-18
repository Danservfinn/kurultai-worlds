import json
import sys

from kurultai_worlds.continuous import main


def test_machine_readable_replay(tmp_path, monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr(sys, "argv", ["worlds", str(tmp_path / "main"), *args])
        main()
        return json.loads(capsys.readouterr().out)

    run("create")
    result = run("advance", "--days", "14")
    assert run("replay", "--output", str(tmp_path / "copy")) == result == run("verify")
