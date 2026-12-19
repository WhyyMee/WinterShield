import asyncio

import httpx
import pytest

from backend.wintershield import optimizer
from backend.wintershield.api import create_app
from backend.wintershield.auth import DevTokens
from backend.wintershield.models import Preview
from backend.wintershield.planning import load_snapshot
from backend.wintershield.replanning import evaluate, preview, reserve_open
from backend.wintershield.service import Error
from scripts.replan_cases import scenario
from scripts.seed_demo import COORD, command, volunteer


def request(svc, item="blanket"):
    return Preview(**command(svc.repo.snapshot()[0], item=item, purpose="replan"))


def approve(svc, report):
    d = report["draft"]
    return svc.execute(
        COORD,
        "plans/approve",
        command(
            d["version"], plan_id=d["plan_id"], snapshot_version=d["snapshot_version"]
        ),
    )


@pytest.mark.parametrize("item", ["blanket", "jacket"])
def test_initial_projection_is_frozen(item):
    svc = scenario(item, "planning")
    s, r = evaluate(svc, COORD, item)
    assert s == load_snapshot(item)
    assert r["comparison"] and r["optimized"]["status"] == "OPTIMAL"


@pytest.mark.parametrize("item", ["blanket", "jacket"])
@pytest.mark.parametrize("case", ["planning", "reduction", "cancellation"])
def test_approval_locks_tasks(item, case):
    svc = scenario(item, case)
    before = svc.repo.audited_snapshot()
    payload = request(svc, item)
    s, r = evaluate(svc, COORD, item)
    assert svc.repo.audited_snapshot() == before
    response = preview(svc, COORD, payload)
    assert response["draft"]["status"] == "DRAFT"
    assert response == preview(svc, COORD, payload)
    assert svc.repo.snapshot()[0] == before[0] + 1
    assert all(svc.repo.get(k) == v for k, v in before[1].items())
    result = approve(svc, response)
    assert all(t["status"] == "OPEN" and not t["owner_id"] for t in result["tasks"])
    assert (
        sum(t["quantity"] for t in result["tasks"])
        == r["optimized"]["metrics"]["planned"]
    )
    for k, v in before[1].items():
        if k.startswith("T#"):
            assert svc.repo.get(k) == v
    assert svc.reconcile(COORD)["ok"]
    if case != "planning":
        assert r["optimized"]["metrics"]["confirmed"] == 10
        assert len([t for t in r["locked_tasks"] if t["status"] == "DELIVERED"]) == 1
        assert (
            next(v for v in s["scenario"]["volunteers"] if v["volunteer_id"] == "V03")[
                "occupied"
            ]
            >= 10
        )
    if case == "reduction":
        assert r["affected"][0]["surplus"] == 10
        assert r["affected"][0]["requires_approval"]
        assert (
            sum(a["quantity"] for a in r["affected"][0]["actions"])
            == r["affected"][0]["quantity"]
        )
    if case == "cancellation":
        assert r["reopened"][0]["quantity"] == (30 if item == "blanket" else 18)
        assert not r["affected"]
        assert svc.repo.get("T#" + r["reopened"][0]["task_id"])["status"] == "OPEN"


def test_reduction_requires_real_approval_before_handoff():
    svc = scenario("blanket", "reduction")
    _, r = evaluate(svc, COORD, "blanket")
    view = r["affected"][0]
    t = svc.repo.get("T#" + view["task_id"])
    with pytest.raises(Error):
        svc.execute(
            volunteer("V01"),
            "tasks/handoff",
            command(
                t["version"], task_id=t["task_id"], accepted=20, request_revision=2
            ),
        )
    for a in view["actions"]:
        result = svc.execute(
            COORD,
            "tasks/resolve",
            command(
                t["version"],
                task_id=t["task_id"],
                destination_request_id=a["demand_id"],
                destination_version=a["destination_version"],
                quantity=a["quantity"],
            ),
        )
        approved = next(x for x in result["tasks"] if x["status"] == "IN_TRANSIT")
        svc.execute(
            volunteer("V01"),
            "tasks/handoff",
            command(
                approved["version"],
                task_id=approved["task_id"],
                request_revision=approved["request_revision"],
                accepted=approved["quantity"],
            ),
        )
        t = next((x for x in result["tasks"] if x["status"] == "NEEDS_REVIEW"), None)
    assert t is None and svc.reconcile(COORD)["ok"]
    assert sum(s["delivered"] for s in svc.read(COORD, "stock")) == 40


@pytest.mark.parametrize("status", ["UNKNOWN", "INFEASIBLE", "MODEL_INVALID"])
def test_no_solution_returns_approved_and_no_writes(monkeypatch, status):
    svc = scenario("blanket", "reduction")
    before = svc.repo.audited_snapshot()
    monkeypatch.setattr(optimizer, "_stage", lambda *args: (status, None, None))
    report = preview(svc, COORD, request(svc))
    result = report["optimized"]
    assert result["retry"] and result["last_approved"] == before[1]["P#wave"]
    assert result["kind"] == "UNCHANGED" and report["draft"] is None
    assert svc.repo.audited_snapshot() == before


def test_real_zero_deadline():
    svc = scenario("jacket", "cancellation")
    before = svc.repo.audited_snapshot()
    r = preview(svc, COORD, request(svc, "jacket"), seconds=0)
    assert r["optimized"]["stages"][0]["status"] == "UNKNOWN"
    assert r["optimized"]["last_approved"]["plan_id"] == "wave"
    assert svc.repo.audited_snapshot() == before


def test_competing_write_after_solve(monkeypatch):
    svc = scenario("blanket", "planning")
    real = optimizer._stage
    once = []

    def change(*args):
        if not once:
            svc.execute(
                COORD,
                "stock/adjust",
                command(1, origin_id="O1", item="blanket", quantity=1, direction="add"),
            )
            once.append(True)
        return real(*args)

    monkeypatch.setattr(optimizer, "_stage", change)
    with pytest.raises(Error) as err:
        preview(svc, COORD, request(svc))
    assert err.value.status == 409
    assert svc.repo.ledger()[-1]["action"] == "stock/adjust"
    assert svc.reconcile(COORD)["ok"]


def test_bin_packing_rejects_fragmented_capacity():
    assert reserve_open([5, 6], [2, 3, 3, 3]) == (0, 0)
    with pytest.raises(Error):
        reserve_open([4, 4], [5])


def test_signed_endpoints():
    svc = scenario("blanket", "planning")
    signer = DevTokens()
    app = create_app(service=svc, verifier=signer)

    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            url = "/v1/plans/compare?item=blanket"
            assert (await client.get(url)).status_code == 401
            client.headers["Authorization"] = "Bearer " + signer.issue(volunteer("V01"))
            assert (await client.get(url)).status_code == 403
            client.headers["Authorization"] = "Bearer " + signer.issue(COORD)
            comp = (await client.get(url)).json()
            assert comp["S02"]["optimized_proposed"] == 39
            payload = command(comp["sequence"], purpose="initial", item="blanket")
            one = await client.post("/v1/plans/preview", json=payload)
            assert one.status_code == 200, one.text
            assert (
                await client.post("/v1/plans/preview", json=payload)
            ).json() == one.json()
            assert one.json()["input_sha256"] == comp["input_sha256"]
            plan = one.json()["draft"]
            assert (
                await client.post(
                    "/v1/plans/approve",
                    json=command(
                        plan["version"],
                        plan_id=plan["plan_id"],
                        snapshot_version=plan["snapshot_version"],
                    ),
                )
            ).status_code == 200
            assert (await client.get("/v1/reconcile")).json()["ok"]
            assert (await client.get("/v1/board")).status_code == 501

    asyncio.run(run())
