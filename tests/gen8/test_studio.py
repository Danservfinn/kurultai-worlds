import threading
from pathlib import Path

import pytest

from app.generation8.model import Reference
from app.generation8.studio import create, server
from kurultai_worlds.continuous import Company, audit


def test_request(tmp_path):
    request = {
        "fixture": "oak-city-air",
        "revision": "1",
        "id": "sample",
        "feeds": ["supplier"],
        "variant": "",
    }
    folder = create(tmp_path, request)
    assert create(tmp_path, request) == folder
    with pytest.raises(ValueError):
        create(tmp_path, dict(request, revision="2"))
    assert create(tmp_path, dict(request, id="other")) != folder


def test_browser_studio(tmp_path):
    sync = pytest.importorskip("playwright.sync_api")
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if not chrome.exists():
        pytest.skip("local browser unavailable")
    with server(tmp_path) as srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            with sync.sync_playwright() as p:
                br = p.chromium.launch(
                    executable_path=str(chrome),
                    args=["--disable-background-networking"],
                )
                page = br.new_page()
                url = f"http://127.0.0.1:{srv.server_port}/"
                page.route(
                    "**/*",
                    lambda r: (
                        r.continue_() if r.request.url.startswith(url) else r.abort()
                    ),
                )
                page.set_default_timeout(5000)
                page.goto(url)
                page.get_by_label("supplier").uncheck()
                page.get_by_text("Create company").click()
                page.get_by_text("Advance 14 days").click()
                page.get_by_text("Day 14 ·").wait_for()
                br.close()
        finally:
            srv.shutdown()
    w = Company(next(tmp_path.glob("*/world.sqlite")))
    assert "supplier" not in w.state["feeds"] and "CARY-7" not in audit(w)["receipts"]


def test_media(tmp_path):
    class Reader(Reference):
        def __init__(self):
            self.parts = []

        def respond(self, obs):
            self.parts.extend(obs.view.get("attachments", []))
            return super().respond(obs)

    reader = Reader()
    Company(tmp_path / "x", operator=reader).days(11)
    assert {p["mime"] for p in reader.parts} == {
        "audio/wav",
        "text/plain",
        "image/svg+xml",
    }


def test_priority_walkthrough(tmp_path):
    from kurultai_worlds.continuous import report

    sync = pytest.importorskip("playwright.sync_api")
    chrome = Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    if not chrome.exists():
        pytest.skip("Chrome unavailable")
    w = Company(tmp_path / "a")
    w.inject("issue", "2027-01-01T01:00", "anomaly", {})
    w.days(1)
    out = tmp_path / "trial.html"
    report(w, out)
    with sync.sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=str(chrome), args=["--disable-background-networking"]
        )
        page = b.new_page(offline=True)
        page.goto(out.as_uri())
        page.get_by_text("Try callback triage").click()
        assert page.locator("li").all_text_contents() == [
            "Member · 80 minutes",
            "Member · 90 minutes",
            "Customer · 60 minutes",
        ]
        w.withdraw("interview")
        report(w, out)
        page.reload()
        assert page.locator("summary").count() == 0
        b.close()
