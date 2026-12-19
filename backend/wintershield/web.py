"""Opt-in Delhi demo. Keep the original API's unconfigured stubs closed."""

from datetime import UTC, datetime, timedelta
from . import models as m
from .dispatch import COORD, Entry, Result
from .repository import Commit
from .service import Service, require, authorize, group, digest, version
from .state import verify
from .planning import load_snapshot, make_snapshot
from .replanning import project
from .scoring import instant
from .weather import fetch


class WebService(Service):
    def __init__(self, repo, item, weather=False):
        super().__init__(repo)
        self.item = item
        self.base = load_snapshot(item)
        self.weather = fetch(self.base["scenario"]["shelters"]) if weather else None

    def expired(self):
        at = (self.weather or {}).get("fetched_at")
        return bool(at and datetime.now(UTC) - instant(at) > timedelta(hours=3))

    def clock(self):
        if self.weather and self.weather.get("fetched_at"):
            return self.weather["fetched_at"]
        return self.base["scenario"]["as_of"]

    def snapshot_for(self, rows, item):
        require(item == self.item, "Different replay item")
        clock = self.clock()
        base = project(
            rows,
            item,
            clock=clock
            if instant(clock) >= instant(self.base["scenario"]["as_of"])
            else None,
        )
        if self.weather and instant(clock) < instant(base["scenario"]["as_of"]):
            clock = base["scenario"]["as_of"]
        d = base["scenario"]
        if self.weather:
            d["as_of"] = clock
            forecast = dict(self.weather)
            if self.expired():
                forecast["error"] = "Open-Meteo forecast older than 3 hours"
            if clock != forecast.get("forecast_start"):
                forecast["error"] = "Open-Meteo window unavailable for replay time"
        else:
            forecast = base["forecast"]
        overrides = {
            k: v
            for k, v in rows["CONFIG"].get("reviews", {}).items()
            if instant(v["valid_until"]) > instant(clock)
            and (not self.weather or instant(v["valid_until"]) > datetime.now(UTC))
        }
        return make_snapshot(d, forecast, base["weights"], overrides)

    def execute(self, actor, action, payload):
        if action == "plans/approve" and self.weather:
            require(not self.expired(), "Forecast expired. Start a new weather run.")
            reviews = self.repo.get("CONFIG").get("reviews", {})
            require(
                all(
                    instant(v["valid_until"]) > datetime.now(UTC)
                    for v in reviews.values()
                ),
                "Manual review expired. Start a fresh run.",
            )
        if action in ("stock/adjust", "requests/revise"):
            data = payload if isinstance(payload, dict) else payload.model_dump()
            require(data["item"] == self.item, "Different run item")
            d = self.base["scenario"]
            if action == "stock/adjust":
                require(
                    data["origin_id"]
                    in {p["origin_id"] for p in d["collection_points"]},
                    "Unknown origin",
                )
            else:
                require(
                    (data["shelter_id"], data["zone_id"])
                    in {(p["shelter_id"], p["zone_id"]) for p in d["shelters"]},
                    "Unknown shelter or zone",
                )
                raw = data.get("reported_at", data.get("report_time"))
                stamp = raw if isinstance(raw, datetime) else instant(raw)
                require(
                    stamp <= max(instant(self.clock()), instant(d["as_of"])),
                    "Report after replay clock",
                )
        return super().execute(actor, action, payload)

    def board(self, actor):
        authorize(actor, COORD)
        seq, rows = self.repo.snapshot()
        snap = self.snapshot_for(rows, self.item)
        d = snap["scenario"]
        zones = []
        for z, x in snap["scores"].items():
            inputs = x["inputs"]
            reason = x["reason"]
            issues = list(x["issues"])
            if self.weather and issues and x["status"] != "NO_NEED":
                issues.insert(
                    0,
                    "Open-Meteo on HOLD · weather readings from SIMULATED REPLAY, 18 Dec 2026",
                )
                inputs = {
                    **inputs,
                    **{
                        k: self.base["scores"][z]["inputs"].get(k)
                        for k in ("min_c_12h", "max_wind_kmh_12h")
                    },
                }
            zones.append(
                m.Zone(
                    zone_id=z,
                    version=rows["CONFIG"]["version"],
                    status="held" if x["status"] == "HOLD" else x["status"].lower(),
                    priority=x["score"],
                    source=x["source"],
                    issues=issues,
                    fetched_at=x["fetched_at"],
                    forecast_start=x["forecast_start"],
                    manual_reason=reason if x["status"] == "MANUAL" else None,
                    manual_until=x.get("valid_until"),
                    contributions=x["contributions"],
                    **{
                        k: inputs.get(k)
                        for k in (
                            "min_c_12h",
                            "max_wind_kmh_12h",
                            "vulnerability",
                            "unmet_share",
                            "wait_hours",
                        )
                    },
                )
            )
        points = []
        for kind, items in (
            ("shelter", d["shelters"]),
            ("origin", d["collection_points"]),
        ):
            for p in items:
                points.append(
                    m.Point(
                        point_id=p[kind + "_id"],
                        kind=kind,
                        zone_id=p.get("zone_id", "hub"),
                        **{k: p[k] for k in ("name", "lat", "lon")},
                    )
                )
        routes = [
            dict(origin_id=o, shelter_id=s, **v)
            for o, row in d["reachability"].items()
            for s, v in row.items()
        ]
        tasks = []
        for t in group(rows, "T"):
            status = t["status"]
            task = {k: t[k] for k in m.Task.model_fields if k in t}
            task.update(
                review_required=status == "NEEDS_REVIEW",
                status={"NEEDS_REVIEW": "held", "VOIDED": "void"}.get(
                    status, status.lower()
                ),
            )
            tasks.append(task)
        return m.Board(
            snapshot_version=seq,
            simulated=True,
            as_of=d["as_of"],
            disclaimer=d["notice"],
            zones=zones,
            points=points,
            routes=routes,
            tasks=tasks,
            stock=group(rows, "S"),
            requests=group(rows, "D"),
        )

    def review(self, actor, c):
        authorize(actor, COORD)
        rid = str(c.request_id)
        sign = digest([actor.model_dump(), "zones/review", c.model_dump(mode="json")])

        def write(tx):
            row = tx.get("CONFIG")
            version(row, c.expected_version)
            require(c.zone_id in self.base["scores"], "Unknown zone")
            require(
                c.valid_until > instant(self.clock())
                and (not self.weather or c.valid_until > datetime.now(UTC)),
                "Review expiry must be future",
            )
            row.setdefault("reviews", {})[c.zone_id] = {
                "score": c.score,
                "note": c.reason.strip(),
                "valid_until": c.valid_until.isoformat(),
            }
            tx.put("CONFIG", row, c.expected_version)
            verify(tx.view())
            e = Entry(
                actor=actor.user_id,
                role=actor.role,
                timestamp=datetime.now(UTC),
                reason=c.reason,
                quantity=0,
                prior_version=c.expected_version,
                new_version=c.expected_version + 1,
                request_id=rid,
                task_id=None,
                sequence=tx.sequence + 1,
                action="zones/review",
                target="CONFIG",
                changes=tx.pending,
            )
            result = Result(
                request_id=rid,
                sequence=e.sequence,
                tasks=[],
                stock=[],
                requests=[],
                plans=[],
            )
            return Commit(
                e.model_dump(mode="json"), result.model_dump(mode="json"), sign
            )

        receipt = self.repo.transaction(rid, write)
        require(receipt["fingerprint"] == sign, "Request ID reused")
        return receipt["response"]
