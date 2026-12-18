"""Mount only on the authenticated Back Office application using its Access dependency."""

import json
import subprocess

from app.digital.contracts import digest
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field


class Study(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    revision: str
    request_id: str = Field(min_length=1, max_length=80)
    feeds: list[str] = Field(max_length=6)
    variant: str = ""


def routes(access, python, root):
    router = APIRouter(prefix="/v1/worlds")

    authenticated = Depends(access)

    def snapshot(a):
        a.allow("administer", "office")
        with a.session() as s:
            if s.data["synthetic"] is not True or s.data["brand"] != "oak":
                raise HTTPException(403)
            return digest([s.data["tenant"], a.actor]), digest(s.data)

    @router.get("/oak")
    def info(a=authenticated):
        return {"revision": snapshot(a)[1], "synthetic": True}

    @router.post("/oak")
    def run(b: Study, a=authenticated):
        scope, revision = snapshot(a)
        if b.revision != revision:
            raise HTTPException(409)
        req = {
            "id": digest([scope, b.request_id]),
            "fixture": "oak-city-air",
            "revision": revision,
            "variant": b.variant,
            "feeds": sorted(set(b.feeds)),
        }
        if not set(req["feeds"]) <= {
            "market",
            "customer",
            "technician",
            "supplier",
            "office",
            "staff",
        }:
            raise HTTPException(422)
        p = subprocess.run(
            [str(python), "-I", "-m", "app.generation8.worker", str(root)],
            check=False,
            input=json.dumps(req),
            text=True,
            capture_output=True,
            env={"PATH": "/usr/bin:/bin"},
        )
        if p.returncode or snapshot(a) != (scope, revision):
            raise HTTPException(409)
        return json.loads(p.stdout)

    return router
