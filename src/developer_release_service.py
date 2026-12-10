"""Explanatory FastAPI entry point for a developer-tools release split."""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from infrai_client import InfraiClient, InfraiError
from release_experiment import Assignment, BuildEvent, ReleaseOperation, assign_release

app = FastAPI(title="Developer release split")


class AssignmentRequest(BaseModel):
    build: BuildEvent
    release: ReleaseOperation


@app.post("/assign", response_model=Assignment)
def assign(request: AssignmentRequest) -> Assignment:
    client = InfraiClient()
    try:
        return assign_release(request.build, request.release, client)
    except InfraiError as exc:
        client_status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(
            status_code=client_status,
            detail={"code": exc.code, "message": str(exc)},
        ) from exc
    finally:
        client.close()
