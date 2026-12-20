"""Public NGO intake. Server-owned pending records never enter planning snapshots.

A decision and all affected item ledgers commit in one DynamoDB transaction.
Only the inbox stores contact information. It is removed on review.
"""
import json
import time
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Request
from pydantic import Field, StrictInt, UUID4, field_validator, model_validator

from . import models as m
from .dispatch import COORD, Revise
from .durable import DurableService
from .dynamo import DynamoRepository
from .teams import SHELTERS, TEAMS, Team, Shift, identity, route, duty, team_info, guard, change_shift
from .repository import Transaction
from .scoring import instant
from .service import Error, authorize, demand_id, digest, require, stage_command, version
from .state import TRANSITIONS

Amount = Annotated[StrictInt, Field(ge=0, le=10000)]
Status = Literal["pending", "accepted", "rejected"]


class Submission(m.Model):
    request_id: UUID4
    expected_version: m.Count
    organization: str = Field(min_length=2, max_length=100)
    contact: str = Field(max_length=160, pattern=r"^[^\s@<>]+@[^\s@<>.]+(?:\.[^\s@<>.]+)+$")
    shelter_id: m.Id
    blanket: Amount
    jacket: Amount

    @field_validator("organization", "contact", mode="before")
    @classmethod
    def clean(cls, value):
        if not isinstance(value, str) or not value.isprintable():
            raise ValueError("Use plain text.")
        return value.strip()

    @model_validator(mode="after")
    def valid(self):
        if self.expected_version or self.shelter_id not in SHELTERS or not (self.blanket or self.jacket):
            raise ValueError("Select a shelter and request at least one unit.")
        return self


class Acknowledgement(m.Model):
    reference: str


class Decision(m.Model):
    request_id: UUID4
    notification_id: UUID4
    expected_version: m.Units
    decision: Literal["accept", "reject"]
    demand_versions: dict[m.Item, m.Units]


class Notice(m.Model):
    notification_id: str
    organization: str
    shelter_id: str
    blanket: int
    jacket: int
    submitted_at: str
    status: Status
    version: int
    decided_at: str | None = None
    assigned_to: str | None = None
    distance_m: int | None = None


class Inbox(m.Model):
    viewer: str
    teams: list[Team]
    queued: int
    pending: list[Notice]
    recent: list[Notice]


class Impact(m.Model):
    item: m.Item
    version: int
    requested: int
    outstanding: int
    additional: int
    reviewing: int


class Review(m.Model):
    notice: Notice
    contact: str
    changes: list[Impact]


class Outcome(m.Model):
    notification_id: str
    status: Literal["accepted", "rejected"]
    changes: list[Impact]


def summary(row):
    return Notice.model_validate({k: row[k] for k in Notice.model_fields if k in row})


class Intake:
    def __init__(self, client, table):
        self.store = DynamoRepository(client, table, "ngo-v1")
        self.client, self.table = client, table

    def commit(self, actions):
        require(len(actions) <= 100 and len(json.dumps(actions).encode()) < 4*1024*1024,
                "Too many affected records for a single decision.", code=422)
        try:
            self.client.transact_write_items(TransactItems=actions)
            return True
        except self.client.exceptions.TransactionCanceledException as exc:
            reasons = {r.get("Code") for r in exc.response.get("CancellationReasons", [])}
            if reasons - {None, "None", "ConditionalCheckFailed", "TransactionConflict"}:
                raise
            return False
        except self.client.exceptions.TransactionConflictException:
            return False

    def submit(self, command, source):
        rid = str(command.request_id)
        data = command.model_dump(mode="json", exclude={"request_id", "expected_version"})
        signature = digest(data)
        row = dict(data, notification_id=rid, version=1, status="pending",
                   submitted_at=datetime.now(UTC).isoformat())
        now = int(time.time())
        row["initial_owner"], row["initial_distance_m"] = route(row["shelter_id"], duty(self.store), now)
        for _ in range(4):
            receipt = self.store._fetch("REF#" + rid)
            if receipt:
                require(receipt["fingerprint"] == signature, "This reference was already used.")
                return Acknowledgement(reference=rid)
            # Counters share the submission transaction. Failed writes and retries cost no slots.
            actions = [self.store._put("REF#" + rid, {"fingerprint": signature}),
                       self.store._put("N#" + rid, row)]
            for bucket, limit in [(digest([now//600, source]), 6), ("all-"+str(now//3600), 100)]:
                key = "RATE#" + bucket
                used = (self.store._fetch(key) or {}).get("used", 0)
                require(used < limit, "Submission limit reached. Please try again later.", code=429)
                actions.append(self.store._put(key, {"used": used + 1}, used, now + 7200))
            if self.commit(actions):
                return Acknowledgement(reference=rid)
        raise Error(409, "Busy. Retry the same submission.")

    def inbox(self, actor):
        name = identity(actor)
        roster, now = duty(self.store), int(time.time())
        pending, recent, queued = [], [], 0
        for row in self.store._query("N#").values():
            if row["status"] == "pending":
                owner, distance = route(row["shelter_id"], roster, now)
                if owner is None:
                    queued += 1
                elif owner == name:
                    pending.append(summary(dict(row,assigned_to=owner,distance_m=distance)))
            elif row.get("assigned_to") == name or (
                not row.get("assigned_to") and row.get("decided_by")==actor.user_id
            ):
                recent.append(summary(row))
        return Inbox(viewer=name,teams=[team_info(k,roster,now) for k in TEAMS],queued=queued,
                     pending=sorted(pending,key=lambda n:n.submitted_at,reverse=True),
                     recent=sorted(recent,key=lambda n:n.decided_at,reverse=True)[:20])

    def pending(self, key, actor, roster):
        name = identity(actor)
        row = self.store._fetch("N#" + str(key))
        require(row is not None, "Request not found.", code=404)
        require(row["status"] == "pending", "Another coordinator already reviewed this request.")
        owner, distance = route(row["shelter_id"], roster, int(time.time()))
        require(owner == name, "Request is outside your current duty assignment.", code=403)
        row.update(assigned_to=owner, distance_m=distance)
        return row

    def affected(self, row):
        for item in ("blanket", "jacket"):
            if not row[item]:
                continue
            service = DurableService(self.client, self.table, item)
            sequence, rows = service.repo.snapshot()
            did = demand_id(row["shelter_id"], item)
            demand = rows["D#" + did]
            active = sum(1 for k,t in rows.items() if k.startswith("T#") and
                         t["demand_id"] == did and t["status"] in TRANSITIONS["revise"][0])
            change = Impact(item=item, version=demand["version"], requested=demand["requested"],
                            outstanding=demand["outstanding"], additional=row[item], reviewing=active)
            yield service, Transaction(rows, sequence), demand, change

    def review(self, actor, key):
        authorize(actor, COORD)
        row = self.pending(key, actor, duty(self.store))
        return Review(notice=summary(row), contact=row["contact"],
                      changes=[change for *_, change in self.affected(row)])

    def decide(self, actor, command):
        authorize(actor, COORD)
        rid, nid = str(command.request_id), str(command.notification_id)
        signature = digest([actor.model_dump(), command.model_dump(mode="json")])

        def replay():
            prior = self.store._fetch("DEC#" + rid)
            if prior:
                require(prior["fingerprint"] == signature, "Decision ID reused.")
                return Outcome.model_validate(prior["result"])

        previous = replay()
        if previous:
            return previous
        try:
            roster = duty(self.store)
            row = self.pending(nid, actor, roster)
            version(row, command.expected_version)
            accept = command.decision == "accept"
            changes, actions = [], []
            if accept:
                require(set(command.demand_versions) == {k for k in ("blanket","jacket") if row[k]},
                        "Review the latest demand before accepting.")
                for svc, tx, demand, change in self.affected(row):
                    item = change.item
                    version(demand, command.demand_versions[item])
                    # Approval time is real. Demand uses the active planning clock, so a
                    # simulated replay is never silently moved past its forecast window.
                    stamp = max(instant(svc.clock()), instant(demand["reported_at"]))
                    revision = Revise(request_id=rid, expected_version=demand["version"],
                        reason=f"NGO request {nid} accepted (+{row[item]} {item}s)",
                        shelter_id=row["shelter_id"], zone_id=demand["zone_id"], item=item,
                        requested=demand["requested"] + row[item], reported_at=stamp.isoformat())
                    entry = stage_command(tx, actor, "requests/revise", revision, signature)
                    entry.event["action"] = "ngo/accept"
                    entry.event["quantity"] = row[item]
                    _, writes = svc.repo.prepare(rid, tx, entry)
                    actions.extend(writes)
                    changes.append(change)
            status = "accepted" if accept else "rejected"
            result = Outcome(notification_id=nid, status=status, changes=changes)
            row.pop("contact")
            row.update(version=2, status=status, decided_at=datetime.now(UTC).isoformat(),
                       decided_by=actor.user_id, decision_id=rid)
            actions.append(self.store._put("N#" + nid, row, 1, int(time.time()) + 30*86400))
            actions.append(self.store._put("DEC#" + rid, {"fingerprint": signature,
                "actor": actor.user_id, "at": row["decided_at"], "result":result.model_dump()}))
            # A shift can end while the two item snapshots are being prepared.
            # Reject an expired assignment, and serialize against changes of duty.
            require(route(row["shelter_id"], roster, int(time.time()))[0] == identity(actor),
                    "Duty changed. Refresh the inbox.")
            actions.append(guard(self.store, roster))
            if self.commit(actions):
                return result
            raise Error(409, "The request or inventory changed. Refresh and review again.")
        except Error:
            previous = replay()
            if previous:
                return previous
            raise


PUBLIC = "/v1/ngo-requests"
INBOX = "/v1/notifications"
DECIDE = INBOX + "/decision"
router = APIRouter(tags=["NGO requests"])
restricted = {"x-roles": list(COORD)}


@router.post(PUBLIC, openapi_extra={"x-roles": ["public"]})
def submit(payload: Submission, request: Request) -> Acknowledgement:
    source = request.scope.get("aws.event", {}).get("requestContext", {}).get("http", {}).get("sourceIp")
    source = source or (request.client.host if request.client else "unknown")
    return request.scope["intake"].submit(payload, source)


@router.get(INBOX, openapi_extra=restricted)
def inbox(request: Request) -> Inbox:
    return request.scope["intake"].inbox(request.scope["ws_actor"])


@router.get(INBOX + "/{notification_id}", openapi_extra=restricted)
def review(notification_id: UUID4, request: Request) -> Review:
    return request.scope["intake"].review(request.scope["ws_actor"], notification_id)


@router.post(DECIDE, openapi_extra=restricted)
def decide(payload: Decision, request: Request) -> Outcome:
    return request.scope["intake"].decide(request.scope["ws_actor"], payload)


@router.post(INBOX + "/duty", openapi_extra=restricted)
def update_duty(payload: Shift, request: Request) -> Team:
    return change_shift(request.scope["intake"],request.scope["ws_actor"],payload,int(time.time()))


SCENARIO = "/v1/plans/scenario"


class ReserveTrial(m.Model):
    """Counterfactual only. No draft, stock mutation, or approval handle."""
    request_id: UUID4
    expected_version: m.Count
    item: m.Item
    origin_id: m.Id
    hold_back: m.Count


class TrialRow(m.Model):
    shelter_id: str
    optimized_proposed: int
    fcfs_proposed: int
    optimized_gap: int
    priority: float | None
    priority_status: str


class Trial(m.Model):
    version: int
    status: str
    input_sha256: str
    remaining_stock: int
    shelters: list[TrialRow]


@router.post(SCENARIO, openapi_extra=restricted)
def trial(payload: ReserveTrial, request: Request) -> Trial:
    from .compare import compare_plans
    from .planning import make_snapshot
    actor = request.scope["ws_actor"]
    authorize(actor, COORD)
    store = request.scope["intake"]
    service = DurableService(store.client, store.table, payload.item)
    seq, rows = service.repo.snapshot()
    require(payload.expected_version==seq, "Stock or demand changed. Refresh before simulating.")
    snap = service.snapshot_for(rows, payload.item)
    points = snap["scenario"]["collection_points"]
    point = next((p for p in points if p["origin_id"]==payload.origin_id),None)
    require(point is not None and payload.hold_back <= point["available"],
            "Choose an existing origin and a quantity within available stock.", code=422)
    point["available"] -= payload.hold_back
    hypothetical = make_snapshot(snap["scenario"],snap["forecast"],snap["weights"],snap["overrides"])
    report = compare_plans(hypothetical)
    return Trial(version=seq, status=report["optimized"]["status"], input_sha256=report["input_sha256"],
                 remaining_stock=sum(p["available"] for p in points),
                 shelters=[TrialRow(**{k:row[k] for k in TrialRow.model_fields}) for row in report["shelters"]])
