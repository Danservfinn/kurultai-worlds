import sys
from pathlib import Path

from app.digital.http import Access, private_routes
from app.digital.sample import company
from app.digital.workspace import Workspace
from fastapi import FastAPI
from fastapi.testclient import TestClient
from product import routes

base = Path.cwd()
ws = Workspace(base / "office.sqlite", base / "unused", "http://127.0.0.1:8800")
ws.start(company())
access = Access(ws, "owner", lambda *_: True, lambda *_: True)
app = FastAPI()


def current():
    return access


app.include_router(private_routes(current))
app.include_router(routes(current, sys.argv[1], base / "studies"))
c = TestClient(app)
url = "/v1/worlds/oak"
revision = c.get(url).json()["revision"]
body = {
    "request_id": "a",
    "revision": revision,
    "feeds": ["supplier", "technician", "customer"],
}
r = c.post(url, json=body)
assert r.status_code == 200 and r.json()["visit"], r.text
assert c.post(url, json=body).json() == r.json()
assert c.post(url, json=dict(body, revision="old")).status_code == 409
assert c.post(url, json=dict(body, feeds=[])).status_code == 409
assert not c.post(url, json=dict(body, request_id="b", feeds=[])).json()["visit"]
access.check = lambda *_: False
assert c.post(url, json=body).status_code == 403
print(
    "PASS | private Back Office routes + installed Worlds worker | idempotency, stale revision, access, feed isolation"
)
