"""Phase 0 checks. None of these executes a real stock mutation."""

import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from jsonschema import Draft202012Validator
from openapi_pydantic import OpenAPI
from pydantic import ValidationError

from backend.wintershield import models as m
from backend.wintershield.api import app, create_app
from scripts.export_contract import ROOT, render

SCHEMA = app.openapi()
KEYS = {"local-c": "coordinator", "local-v": "volunteer"}
PREVIEW = create_app(KEYS)
BASE = {
    "request_id": str(uuid4()),
    "expected_version": 1,
    "reason": "Simulated relief dispatch",
}
STOCK = {
    **BASE,
    "origin_id": "O1",
    "item": "blanket",
    "direction": "add",
    "quantity": 50,
}
REQUEST = {
    **BASE,
    "shelter_id": "A",
    "zone_id": "Z1",
    "item": "blanket",
    "requested": 30,
    "reported_at": "2026-12-18T09:00:00+05:30",
}
TASK = {**BASE, "task_id": "T1"}
WRITES = {
    "stock/adjust": STOCK,
    "requests/revise": REQUEST,
    "zones/vulnerability": {**BASE, "zone_id": "Z1", "vulnerability": 0.4},
    "zones/review": {
        **BASE,
        "zone_id": "Z1",
        "score": 74,
        "valid_until": "2026-12-18T12:00:00Z",
    },
    "plans/preview": {**BASE, "purpose": "initial", "item": "blanket"},
    "plans/approve": {**BASE, "plan_id": "P1", "snapshot_version": 1},
    "tasks/void": TASK,
    "tasks/resolve": {
        **TASK,
        "destination_request_id": "B",
        "destination_version": 1,
        "quantity": 10,
    },
    "tasks/confirm-return": {**TASK, "origin_id": "O1", "received": 10},
    "tasks/claim": TASK,
    "tasks/release": TASK,
    "tasks/pickup": TASK,
    "tasks/return": TASK,
    "tasks/handoff": {**TASK, "request_revision": 2, "accepted": 20},
}
VOLUNTEER = {
    "tasks/" + op for op in ("claim", "release", "pickup", "return", "handoff")
}


def call(path, token=None, data=None, server=PREVIEW):
    async def execute():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=server), base_url="http://test"
        ) as client:
            headers = {"Authorization": "Bearer " + token} if token else {}
            if data is None:
                return await client.get(path, headers=headers)
            return await client.post(path, headers=headers, json=data)

    return asyncio.run(execute())


def test_openapi_and_saved_export():
    assert (ROOT / "docs/openapi.json").read_text(encoding="utf-8") == render()
    OpenAPI.model_validate(SCHEMA)
    # The compatibility fixture and live API intentionally expose different contracts.
    assert "/openapi.json" in call("/docs", server=app).text
    assert call("/openapi.json", server=app).json() == SCHEMA
    assert "/openapi.json" in call("/docs", server=PREVIEW).text
    assert call("/openapi.json", server=PREVIEW).json() == PREVIEW.openapi()
    for schema in SCHEMA["components"]["schemas"].values():
        Draft202012Validator.check_schema(schema)

    def resolve(value):
        if isinstance(value, dict):
            if "$ref" in value:
                assert value["$ref"].startswith("#/")
                target = SCHEMA
                for key in value["$ref"][2:].split("/"):
                    target = target[key]
            for item in value.values():
                resolve(item)
        elif isinstance(value, list):
            for item in value:
                resolve(item)

    resolve(SCHEMA)


def test_role_and_version_metadata():
    operations = set()
    assert {p for p, v in SCHEMA["paths"].items() if "post" in v} == {
        "/v1/" + p for p in WRITES
    }
    for path, methods in SCHEMA["paths"].items():
        for method, op in methods.items():
            assert op["operationId"] not in operations
            operations.add(op["operationId"])
            if path == "/health":
                continue
            assert op["security"] == [{"AccessToken": []}]
            assert op["x-roles"]
            if method == "post":
                assert op["x-version-target"] and "409" in op["responses"]
                ref = op["requestBody"]["content"]["application/json"]["schema"]["$ref"]
                model = SCHEMA["components"]["schemas"][ref.split("/")[-1]]
                assert {"request_id", "expected_version", "reason"} <= set(
                    model["required"]
                )
                assert model["additionalProperties"] is False


@pytest.mark.parametrize("route", WRITES)
def test_write_boundary(route):
    allowed, denied = (
        ("local-v", "local-c") if route in VOLUNTEER else ("local-c", "local-v")
    )
    path = "/v1/" + route
    data = WRITES[route]
    assert call(path, None, data).status_code == 401
    assert call(path, denied, data).status_code == 403
    assert call(path, allowed, data).status_code == 501
    for field in BASE:
        assert (
            call(
                path, allowed, {k: v for k, v in data.items() if k != field}
            ).status_code
            == 422
        )


def test_read_boundaries_and_fail_closed_default():
    assert call("/health").json() == {"phase": "contract", "writes_enabled": False}
    assert call("/v1/board", "local-c", server=app).status_code == 401
    assert call("/v1/board", "local-v").status_code == 403
    assert call("/v1/tasks", "local-c").status_code == 403
    assert call("/v1/tasks/T1", "local-v").status_code == 501
    assert call("/v1/tasks/T1", "forged").status_code == 401


@pytest.mark.parametrize(
    "change",
    [{"quantity": bad} for bad in [True, 0, -1, 0.5, 1.0, "5", None]]
    + [
        {"expected_version": -1},
        {"expected_version": False},
        {"actor": "admin"},
        {"reason": "   "},
        {"item": "food"},
        {"request_id": "bad"},
    ],
)
def test_invalid_stock_command(change):
    assert call("/v1/stock/adjust", "local-c", {**STOCK, **change}).status_code == 422


def test_demand_revision_and_offset():
    for value in [None, 1000000000, "2026-12-18T09:00:00"]:
        assert (
            call(
                "/v1/requests/revise", "local-c", {**REQUEST, "reported_at": value}
            ).status_code
            == 422
        )
    assert (
        call("/v1/requests/revise", "local-c", {**REQUEST, "requested": 0}).status_code
        == 501
    )
    assert (
        call("/v1/requests/revise", "local-c", {**REQUEST, "requested": -1}).status_code
        == 422
    )


def test_inconsistent_response_rejected():
    row = {
        "version": 1,
        "item": "blanket",
        "origin_id": "O1",
        "net_donations": 50,
        "available": 20,
        "reserved": 0,
        "in_transit": 10,
        "delivered": 20,
    }
    assert m.Stock(**row).net_donations == 50
    with pytest.raises(ValidationError):
        m.Stock(**{**row, "available": 30})
    with pytest.raises(ValidationError):
        m.Stock(**{**row, "available": 31, "in_transit": -1})


def test_table_keys():
    table = json.loads((ROOT / "infra/table.json").read_text())["Resources"][
        "WinterShield"
    ]["Properties"]
    assert [(key["AttributeName"], key["KeyType"]) for key in table["KeySchema"]] == [
        ("PK", "HASH"),
        ("SK", "RANGE"),
    ]
    assert table["BillingMode"] == "PAY_PER_REQUEST"
