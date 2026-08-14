import time

from app.workflows import product_image


def wait_for_run(client, run_id: str, timeout: float = 5.0) -> dict:
    deadline = time.time() + timeout
    while time.time() < deadline:
        run = client.get(f"/api/runs/{run_id}").json()
        if run["status"] in ("succeeded", "failed"):
            return run
        time.sleep(0.05)
    raise TimeoutError(f"Run {run_id} did not finish within {timeout}s")


def trigger(client, project_id: str, workflow_type: str, inputs: dict, asset_id=None) -> dict:
    resp = client.post(
        f"/api/projects/{project_id}/runs",
        json={"workflow_type": workflow_type, "inputs": inputs, "asset_id": asset_id},
    )
    assert resp.status_code == 202, resp.text
    return resp.json()


def test_projects_seeded(client):
    projects = client.get("/api/projects").json()
    assert len(projects) >= 2
    assert projects[0]["name"]


def test_workflow_types_listed_with_schemas(client):
    types = {w["type_name"]: w for w in client.get("/api/workflows").json()}
    assert {"marketing_copy", "product_image"} <= set(types)
    # The UI builds forms from these schemas.
    assert "topic" in types["marketing_copy"]["input_schema"]["properties"]


def test_successful_run_creates_asset_and_version(client, project_id):
    run = trigger(client, project_id, "marketing_copy", {"topic": "Solar panels"})
    assert run["status"] == "queued"

    done = wait_for_run(client, run["id"])
    assert done["status"] == "succeeded"
    assert done["asset_id"] is not None
    assert done["cost_usd"] > 0
    assert done["latency_ms"] >= 0

    asset = client.get(f"/api/assets/{done['asset_id']}").json()
    assert asset["name"] == "Solar panels"
    assert len(asset["versions"]) == 1
    assert asset["versions"][0]["content"]["kind"] == "text"
    assert asset["versions"][0]["created_by_run_id"] == run["id"]


def test_rerun_on_asset_creates_new_version_not_new_asset(client, project_id):
    first = wait_for_run(
        client, trigger(client, project_id, "marketing_copy", {"topic": "Bikes"})["id"]
    )
    asset_id = first["asset_id"]

    second = wait_for_run(
        client,
        trigger(
            client,
            project_id,
            "marketing_copy",
            {"topic": "Bikes", "tone": "playful"},
            asset_id=asset_id,
        )["id"],
    )
    assert second["asset_id"] == asset_id

    asset = client.get(f"/api/assets/{asset_id}").json()
    assert [v["version_number"] for v in asset["versions"]] == [1, 2]
    assert asset["latest_version"]["version_number"] == 2

    assets = client.get(f"/api/projects/{project_id}/assets").json()
    assert sum(1 for a in assets if a["id"] == asset_id) == 1


def test_failed_run_is_retryable_and_keeps_inputs(client, project_id, monkeypatch):
    monkeypatch.setattr(product_image, "FORCE_FAILURE", True)
    inputs = {"subject": "Red sneaker", "style": "3d-render"}
    failed = wait_for_run(client, trigger(client, project_id, "product_image", inputs)["id"])
    assert failed["status"] == "failed"
    assert "503" in failed["error"]
    assert failed["asset_id"] is None

    monkeypatch.setattr(product_image, "FORCE_FAILURE", False)
    retry = client.post(f"/api/runs/{failed['id']}/retry")
    assert retry.status_code == 202
    retry_run = retry.json()
    # Inputs survived the failure verbatim (with defaults applied).
    assert retry_run["inputs"]["subject"] == "Red sneaker"
    assert retry_run["inputs"]["style"] == "3d-render"
    assert retry_run["retry_of_run_id"] == failed["id"]

    done = wait_for_run(client, retry_run["id"])
    assert done["status"] == "succeeded"
    assert done["asset_id"] is not None


def test_retry_rejected_for_non_failed_runs(client, project_id):
    run = wait_for_run(client, trigger(client, project_id, "marketing_copy", {"topic": "X"})["id"])
    assert run["status"] == "succeeded"
    assert client.post(f"/api/runs/{run['id']}/retry").status_code == 409


def test_invalid_inputs_rejected_synchronously(client, project_id):
    resp = client.post(
        f"/api/projects/{project_id}/runs",
        json={"workflow_type": "marketing_copy", "inputs": {"tone": "sarcastic"}},
    )
    assert resp.status_code == 422


def test_unknown_workflow_type_rejected(client, project_id):
    resp = client.post(
        f"/api/projects/{project_id}/runs",
        json={"workflow_type": "does_not_exist", "inputs": {}},
    )
    assert resp.status_code == 422
