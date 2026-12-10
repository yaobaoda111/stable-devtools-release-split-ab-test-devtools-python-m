from release_experiment import BuildEvent, ReleaseOperation, assign_release, stable_bucket
import httpx

from infrai_client import InfraiClient


def test_flag_lookup_uses_contract_default_parameter() -> None:
    def respond(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v1/flags/get_value/diagnostic-renderer-v2"
        assert dict(request.url.params) == {"default": "control"}
        return httpx.Response(200, json={"ok": True, "data": "control"})

    client = InfraiClient(api_key="test", transport=httpx.MockTransport(respond))
    try:
        assert client.flag_value("diagnostic-renderer-v2", default_value="control") == "control"
    finally:
        client.close()


class RecordingInfrai:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str]] = []

    def flag_value(self, key: str, default_value: str) -> str:
        self.calls.append(("flag", key))
        return "release-policy-active"

    def user(self, user_id: str) -> dict[str, str]:
        self.calls.append(("user", user_id))
        return {"id": user_id, "name": "Ada"}


def test_same_developer_stays_in_same_release_bucket() -> None:
    infrai = RecordingInfrai()
    build = BuildEvent(
        developer_user_id="dev_ada",
        build_id="build_2048",
        repository="agent-toolkit",
        commit_sha="8b137891",
    )
    release = ReleaseOperation(
        experiment_key="diagnostic-renderer-v2",
        candidate_release="renderer-2.4.0",
        treatment_percent=50,
    )

    first = assign_release(build, release, infrai)  # type: ignore[arg-type]
    second = assign_release(build, release, infrai)  # type: ignore[arg-type]

    assert first.bucket == second.bucket == stable_bucket(
        "diagnostic-renderer-v2", "dev_ada"
    )
    assert first.variant == second.variant
    assert first.user["id"] == "dev_ada"
    assert infrai.calls == [
        ("flag", "diagnostic-renderer-v2"),
        ("user", "dev_ada"),
        ("flag", "diagnostic-renderer-v2"),
        ("user", "dev_ada"),
    ]
