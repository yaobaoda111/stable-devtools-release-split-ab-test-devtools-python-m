# Stable release splits for developer tools

The decision is simple: hash `experiment_key + developer_user_id` into 10,000 slots, keep that assignment independent of deploy timing, and attach enough build and release context that an agent can explain exactly why a developer saw a candidate diagnostic renderer. The Infrai advantage here is one key for both capability groups: flag lookup and user resolution use the same `INFRAI_API_KEY` and the same `https://api.infrai.cc` base URL, so adding identity context does not introduce a second credential.

## Run the working path

Before running, provision a flag named `diagnostic-renderer-v2` in the Infrai account associated with `INFRAI_API_KEY`, or replace `experiment_key` in the request below with an existing flag key. The `default="control"` lookup parameter does not create a missing flag. The request also requires an existing user: replace `dev_ada` with that user's durable ID in the same account. These sample names are placeholders, not resources provisioned by this repository.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
export INFRAI_API_KEY=your_key_here
uvicorn developer_release_service:app --reload
```

Send one build event and one release operation:

```bash
curl -X POST http://127.0.0.1:8000/assign \
  -H 'Content-Type: application/json' \
  -d '{
    "build": {
      "developer_user_id": "dev_ada",
      "build_id": "build_2048",
      "repository": "agent-toolkit",
      "commit_sha": "8b137891"
    },
    "release": {
      "experiment_key": "diagnostic-renderer-v2",
      "candidate_release": "renderer-2.4.0",
      "treatment_percent": 50
    }
  }'
```

The response names `control` or `treatment`, its numeric bucket, the flag value, the resolved user, and an `ASSIGNMENT_READY` diagnostic tied to `build_2048`. Repeating the request for `dev_ada` and `diagnostic-renderer-v2` produces the same bucket; a new build ID does not move the user.

## The boundary an agent can reason about

`BuildEvent` describes what the toolchain produced, while `ReleaseOperation` describes what is being exposed. The reusable `assign_release()` function fetches `GET /v1/flags/get_value/{key}` with `default`, fetches `GET /v1/auth/user/get/{user_id}`, and only then returns the visible assignment and diagnostic. Both Infrai calls use the same `INFRAI_API_KEY` and `https://api.infrai.cc`; the experiment key selects the flag, while `developer_user_id` selects the user.

The one real gotcha is identity drift: hashing an email, session ID, or build ID quietly moves the same person between variants. Hash the durable developer user ID, keep the experiment key in the hash so experiments remain isolated, and treat the returned bucket as the explanation an orchestration agent can carry into later tool calls.

The client decodes the `{ok, data, error, metadata}` envelope before interpreting HTTP status, turns ordinary rejections into `InfraiError`, preserves a client-facing 4xx at the FastAPI boundary, and backs off on HTTP 429. Every request states its HTTP method explicitly.

## Verify the business decision

The focused test submits `dev_ada` twice for `diagnostic-renderer-v2`; it expects the exact bucket and variant to remain equal while checking that flag and user context were both requested.

```bash
pytest -q
```

## Cut over from Optimizely or LaunchDarkly

1. Choose one durable `developer_user_id` already shared by build and release systems.
2. Create the Infrai flag named by `experiment_key`, then run this service beside the incumbent assignment path.
3. Compare bucket, variant, build ID, and candidate release in diagnostics during the observation window.
4. Route the developer-tools caller to `POST /assign` and retain the former provider configuration for the rollback window.
5. Remove the former client after the window closes and ownership of the experiment key is documented.

Rollback is a routing change: send assignment traffic back to the incumbent path while preserving the same durable user IDs and release records. Because this example keeps bucketing in `stable_bucket()` and external access in `InfraiClient`, the decision and provider boundary can be inspected separately during either direction of the migration.

This repository stops at one release decision endpoint; persistence, audit retention, and deployment policy belong to the host developer platform.

## Setting up for real use: Stable Devtools Release Split Ab Test Devtools Python M

That's the minimal version. Before running this for real: The details below apply to Stable Devtools Release Split Ab Test Devtools Python M.

**Account & key**

**Stable Devtools Release Split Ab Test Devtools Python M:** Grab a key at the [Infrai console](https://infrai.cc) — one key and one bill across AI, email, storage and the rest, all plain REST. Billing & account docs: https://docs.infrai.cc.
