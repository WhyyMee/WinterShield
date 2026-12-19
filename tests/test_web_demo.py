import asyncio
import io
import json
from datetime import datetime, timedelta, UTC
from uuid import uuid4
import pytest
import httpx
from scripts.web_demo import Demo, COORD, volunteer
from scripts.seed_demo import command
from backend.wintershield.weather import fetch


def run(test):
    def wrapper():
        async def execute():
            server = Demo()
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=server), base_url="http://test"
            ) as c:

                async def send(path, body=None, actor=COORD, code=200, **options):
                    headers = {
                        "authorization": "Bearer " + server.tokens.issue(actor),
                        "x-demo-run": options.get("run", "initial"),
                        "x-demo-item": options.get("item", "blanket"),
                        "x-demo-weather": options.get("weather", "replay"),
                    }
                    res = await c.request(
                        "POST" if body else "GET",
                        "/v1/" + path,
                        headers=headers,
                        json=body,
                    )
                    if code:
                        assert res.status_code == code, res.text
                    return res.json() if code else res

                await test(send)

        asyncio.run(execute())

    return wrapper


@run
async def test_real_demo_flow(send):
    b = await send("board")
    assert sum(x["available"] for x in b["stock"]) == 500 and len(b["zones"]) == 10
    assert sum(x["outstanding"] for x in b["requests"]) == 700
    assert len(b["points"]) == 13 and len(b["routes"]) == 30
    p = await send("plans/compare?item=blanket")
    assert p["S02"]["optimized_proposed"] == 39
    d = (
        await send(
            "plans/preview",
            command(b["snapshot_version"], item="blanket", purpose="initial"),
        )
    )["draft"]
    r = await send(
        "plans/approve",
        command(
            d["version"], plan_id=d["plan_id"], snapshot_version=d["snapshot_version"]
        ),
    )
    t = next(
        t
        for t in r["tasks"]
        if t["origin_id"] == "O1" and t["quantity"] == 50 and t["shelter_id"] == "S01"
    )
    wins = await asyncio.gather(
        *(
            send(
                "tasks/claim",
                command(t["version"], task_id=t["task_id"]),
                volunteer(v),
                0,
            )
            for v in ["V01", "V04"]
        )
    )
    assert sorted(r.status_code for r in wins) == [200, 409]
    loser = next(r.json() for r in wins if r.status_code == 409)
    assert loser["current"]["status"] == "CLAIMED"
    t = next(r.json()["tasks"][0] for r in wins if r.status_code == 200)
    actor = volunteer(t["owner_id"])
    assert (await send("tasks", actor=actor))["available_capacity"] == 0
    await send("tasks/pickup", command(t["version"], task_id=t["task_id"]), actor)
    b = await send("board")
    d = next(x for x in b["requests"] if x["shelter_id"] == "S01")
    await send(
        "requests/revise",
        command(
            d["version"],
            item="blanket",
            shelter_id="S01",
            zone_id="Z01",
            requested_total=40,
            report_time=b["as_of"],
        ),
    )
    p = await send("plans/compare?item=blanket")
    assert p["affected"][0]["surplus"] == 10
    t = next(x for x in (await send("tasks"))["tasks"] if x["status"] == "NEEDS_REVIEW")
    await send("tasks/return", command(t["version"], task_id=t["task_id"]))
    await send(
        "tasks/confirm-return",
        command(t["version"] + 1, origin_id="O1", received=50, task_id=t["task_id"]),
    )
    assert (await send("reconcile"))["ok"]
    assert (await send("ledger"))[-1]["action"] == "tasks/confirm-return"
    assert (
        sum(x["available"] for x in (await send("board", run=str(uuid4())))["stock"])
        == 500
    )


@run
async def test_dashboard_versions(send):
    await send("board", actor=volunteer("V01"), code=403)
    b = await send("board", item="jacket")
    assert sum(x["available"] for x in b["stock"]) == 180
    d = (
        await send(
            "plans/preview",
            command(b["snapshot_version"], item="jacket", purpose="initial"),
            item="jacket",
        )
    )["draft"]
    await send(
        "stock/adjust",
        command(1, item="jacket", origin_id="O1", quantity=1, direction="add"),
        item="jacket",
    )
    r = await send(
        "plans/approve",
        command(1, plan_id=d["plan_id"], snapshot_version=d["snapshot_version"]),
        code=409,
        item="jacket",
    )
    assert r["current"]["version"] == 2 and r["current"]["available"] == 66


def test_hold_review(monkeypatch):
    monkeypatch.setattr(
        "backend.wintershield.web.fetch",
        lambda _: dict(error="Open-Meteo fetch failed", source="Open-Meteo", zones={}),
    )

    @run
    async def test(send):
        async def go(*args, **kwargs):
            return await send(*args, **kwargs, weather="open")

        b = await go("board")
        assert all(z["status"] == "held" and z["priority"] is None for z in b["zones"])
        assert len((await go("plans/compare?item=blanket"))["optimized"]["held"]) == 10
        c = command(
            b["zones"][0]["version"],
            zone_id="Z01",
            score=87,
            valid_until=(datetime.now(UTC) + timedelta(days=60)).isoformat(),
        )
        await go("zones/review", {**c, "reason": " "}, code=422)
        await go("zones/review", c, actor=volunteer("V01"), code=403)
        assert await go("zones/review", c) == await go("zones/review", c)
        assert (await go("board"))["zones"][0]["priority"] == 87
        r = await go("plans/compare?item=blanket")
        assert {t["shelter_id"] for t in r["optimized"]["trips"]} == {"S01"}
        assert (await go("reconcile"))["ok"]

    test()


def test_open_meteo_window():
    now = datetime(2026, 12, 19, 10, tzinfo=UTC)

    def mock(url, timeout):
        assert "wind_speed_unit=kmh" in url
        return io.BytesIO(
            json.dumps(
                [
                    {
                        "hourly": {
                            "time": [
                                (now + timedelta(hours=i)).strftime("%Y-%m-%dT%H:00")
                                for i in range(12)
                            ],
                            "temperature_2m": list(range(12)),
                            "wind_speed_10m": [10] * 12,
                        }
                    }
                ]
            ).encode()
        )

    f = fetch([{"lat": 28, "lon": 77, "zone_id": "Z01"}], now, mock)
    assert f["zones"]["Z01"]["temperature_c"] == list(range(12))


def test_expired_weather_never_ranks_replay_silently(monkeypatch):
    old = (datetime.now(UTC) - timedelta(hours=4)).isoformat()
    monkeypatch.setattr(
        "backend.wintershield.web.fetch",
        lambda _: dict(
            fetched_at=old,
            forecast_start=old,
            step_hours=1,
            source="Open-Meteo",
            zones={},
        ),
    )

    @run
    async def test(send):
        b = await send("board", weather="open")
        for zone in b["zones"]:
            assert zone["priority"] is None
            assert zone["min_c_12h"] is not None
            assert "SIMULATED REPLAY" in zone["issues"][0]
        assert (await send("plans/compare?item=blanket", weather="open"))["optimized"][
            "status"
        ] == "NO_ELIGIBLE_DEMAND"

    test()


@run
async def test_original_source_and_live_hash_match(send):
    from backend.wintershield.planning import ROOT

    for item in ("blanket", "jacket"):
        expected = json.loads(
            (
                ROOT / "results" / "phase3" / item / "planning" / "comparison.json"
            ).read_text()
        )
        got = await send("plans/compare?item=" + item, item=item)
        assert got["input_sha256"] == expected["input_sha256"]
        assert got["comparison"] == expected["comparison"]
