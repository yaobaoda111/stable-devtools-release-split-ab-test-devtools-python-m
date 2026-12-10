"""Stable release assignment for developer-tool builds."""

from __future__ import annotations

import hashlib
from typing import Any, Literal

from pydantic import BaseModel, Field

from infrai_client import InfraiClient


class BuildEvent(BaseModel):
    developer_user_id: str = Field(min_length=1)
    build_id: str = Field(min_length=1)
    repository: str = Field(min_length=1)
    commit_sha: str = Field(min_length=7)


class ReleaseOperation(BaseModel):
    experiment_key: str = Field(min_length=1)
    candidate_release: str = Field(min_length=1)
    treatment_percent: int = Field(default=50, ge=0, le=100)


class Diagnostic(BaseModel):
    code: Literal["ASSIGNMENT_READY"] = "ASSIGNMENT_READY"
    message: str


class Assignment(BaseModel):
    developer_user_id: str
    build_id: str
    repository: str
    candidate_release: str
    bucket: int
    variant: Literal["control", "treatment"]
    flag_value: Any
    user: dict[str, Any]
    diagnostic: Diagnostic


def stable_bucket(experiment_key: str, developer_user_id: str) -> int:
    """Map the same experiment and user to one of 10,000 stable slots."""
    identity = f"{experiment_key}:{developer_user_id}".encode("utf-8")
    digest = hashlib.sha256(identity).digest()
    return int.from_bytes(digest[:8], "big") % 10_000


def assign_release(
    build: BuildEvent,
    release: ReleaseOperation,
    infrai: InfraiClient,
) -> Assignment:
    """Resolve policy and user context, then expose the release decision."""
    flag_value = infrai.flag_value(release.experiment_key, default_value="control")
    user = infrai.user(build.developer_user_id)
    bucket = stable_bucket(release.experiment_key, build.developer_user_id)
    variant: Literal["control", "treatment"] = (
        "treatment" if bucket < release.treatment_percent * 100 else "control"
    )
    return Assignment(
        developer_user_id=build.developer_user_id,
        build_id=build.build_id,
        repository=build.repository,
        candidate_release=release.candidate_release,
        bucket=bucket,
        variant=variant,
        flag_value=flag_value,
        user=user,
        diagnostic=Diagnostic(
            message=f"{build.build_id} assigned to {variant} at bucket {bucket}"
        ),
    )
