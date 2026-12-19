"""Single source of truth for the API's JSON shapes. No persistence in Phase 0."""

from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictInt,
    model_validator,
)

Id = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")]
Count = Annotated[StrictInt, Field(ge=0)]
Units = Annotated[StrictInt, Field(gt=0)]
Share = Annotated[float, Field(strict=True, ge=0, le=1)]
Score = Annotated[float, Field(strict=True, ge=0, le=100)]
Reason = Annotated[str, Field(min_length=1, max_length=240, pattern=r"\S")]
Item = Literal["blanket", "jacket"]
Role = Literal["coordinator", "volunteer"]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


def require_timestamp(value):
    if not isinstance(value, str) or "T" not in value:
        raise ValueError("Expected an ISO 8601 date-time with a UTC offset")
    return value


Timestamp = Annotated[AwareDatetime, BeforeValidator(require_timestamp)]


class Command(Model):
    request_id: UUID = Field(
        description="Unique per actor and operation attempt. Reuse only for an identical retry."
    )
    expected_version: Count = Field(
        description="Version of the target identified by the operation. Zero creates a new record."
    )
    reason: Reason


class AdjustStock(Command):
    origin_id: Id
    item: Item
    direction: Literal["add", "remove"]
    quantity: Units


class ReviseRequest(Command):
    shelter_id: Id
    zone_id: Id
    item: Item
    requested: Count = Field(
        description="New total including prior deliveries. Zero cancels an undelivered request."
    )
    reported_at: Timestamp


class ExistingCommand(Command):
    expected_version: Units


class SetVulnerability(ExistingCommand):
    zone_id: Id
    vulnerability: Share


class ReviewPriority(ExistingCommand):
    zone_id: Id
    score: Score
    valid_until: Timestamp


class Preview(Command):
    item: Item
    purpose: Literal["initial", "replan"]


class Approve(ExistingCommand):
    plan_id: Id
    snapshot_version: Count


class TaskCommand(ExistingCommand):
    task_id: Id


class Handoff(TaskCommand):
    request_revision: Units
    accepted: Units


class ResolveLoad(TaskCommand):
    destination_request_id: Id
    destination_version: Units
    quantity: Units = Field(
        description="Approved portion. Any remainder stays in transit on a separate held task."
    )


class ConfirmReturn(TaskCommand):
    origin_id: Id
    received: Units


class Stock(Model):
    version: Units
    origin_id: Id
    item: Item
    net_donations: Count
    available: Count
    reserved: Count
    in_transit: Count
    delivered: Count

    @model_validator(mode="after")
    def conserved(self) -> Self:
        if (
            self.net_donations
            != self.available + self.reserved + self.in_transit + self.delivered
        ):
            raise ValueError("Unbalanced inventory")
        return self


class Demand(Model):
    demand_id: Id
    version: Units
    revision: Units
    shelter_id: Id
    zone_id: Id
    item: Item
    requested: Count
    reported_at: AwareDatetime
    delivered: Count
    outstanding: Count
    committed: Count

    @model_validator(mode="after")
    def reconciled(self) -> Self:
        if (
            self.outstanding != self.requested - self.delivered
            or self.committed > self.outstanding
        ):
            raise ValueError("Invalid outstanding or committed quantity")
        return self


class Zone(Model):
    zone_id: Id
    version: Units
    status: Literal["ranked", "held", "manual", "replay", "no_need"]
    priority: Score | None
    issues: list[str]
    source: str | None
    fetched_at: AwareDatetime | None
    forecast_start: AwareDatetime | None
    min_c_12h: float | None
    max_wind_kmh_12h: Annotated[float, Field(ge=0)] | None
    vulnerability: Share | None
    unmet_share: Share | None
    wait_hours: Annotated[float, Field(ge=0)] | None
    contributions: dict[
        Literal["cold", "vulnerability", "unmet", "wind", "waiting"], Score
    ]
    manual_reason: Reason | None
    manual_until: AwareDatetime | None

    @model_validator(mode="after")
    def ranking(self) -> Self:
        if (self.priority is None) != (self.status in ("held", "no_need")):
            raise ValueError("Only eligible zones get a priority")
        if self.status == "held" and not self.issues:
            raise ValueError("Explain the hold")
        if self.status == "manual" and (
            not self.manual_reason or not self.manual_until
        ):
            raise ValueError("Manual priority requires a reason and expiry")
        return self


class Point(Model):
    point_id: Id
    name: str
    kind: Literal["origin", "shelter"]
    zone_id: Id
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class Route(Model):
    origin_id: Id
    shelter_id: Id
    straight_line_m: Count
    reachable: bool


class Task(Model):
    task_id: Id
    version: Units
    parent_id: Id | None
    origin_id: Id
    item: Item
    demand_id: Id
    shelter_id: Id
    request_revision: Units
    quantity: Units
    status: Literal[
        "open",
        "claimed",
        "in_transit",
        "held",
        "return_pending",
        "returned",
        "delivered",
        "void",
    ]
    owner_id: Id | None = Field(description="Redacted for other volunteers.")
    review_required: bool


class Board(Model):
    snapshot_version: Count
    simulated: bool
    as_of: AwareDatetime
    disclaimer: str
    points: list[Point]
    routes: list[Route]
    zones: list[Zone]
    stock: list[Stock]
    requests: list[Demand]
    tasks: list[Task]


class Pickups(Model):
    available_capacity: Count
    points: list[Point]
    tasks: list[Task]


class Trip(Model):
    origin_id: Id
    demand_id: Id
    shelter_id: Id
    item: Item
    quantity: Units
    distance_m: Count
    reason: Reason


class Gap(Model):
    demand_id: Id
    requested: Count
    delivered: Count
    committed: Count
    proposed: Count
    remaining: Count
    constraints: list[
        Literal[
            "stock",
            "capacity",
            "unreachable",
            "priority_hold",
            "solver_limit",
            "review",
        ]
    ]


class Outcome(Model):
    trips: list[Trip]
    needs: list[Gap]
    high_priority_coverage: Share | None = Field(
        description="Null means N/A when high-priority requested units equal zero."
    )
    unmet_units: Count
    distance_m: Count


class Plan(Model):
    plan_id: Id
    version: Units
    snapshot_version: Count
    as_of: AwareDatetime
    expires_at: AwareDatetime
    item: Item
    status: Literal["draft", "approved"]
    solver: Literal["optimal", "feasible_partial"]
    fcfs: Outcome
    optimized: Outcome
    difference_pp: float | None = Field(
        ge=-100, le=100, description="100 × (optimized coverage − FCFS coverage)."
    )


class Change(Model):
    request_id: UUID
    snapshot_version: Count
    stock: list[Stock]
    requests: list[Demand]
    tasks: list[Task]
    zones: list[Zone]
    plan: Plan | None


class Event(Model):
    request_id: UUID
    actor: Id
    timestamp: AwareDatetime
    reason: Reason
    action: str
    target: str
    quantity: Count
    prior_version: Count
    version: Units


class Conflict(Model):
    code: Literal[
        "stale",
        "taken",
        "capacity",
        "key_reuse",
        "balance",
        "invalid_state",
        "expired",
        "limit",
    ]
    message: str
    snapshot_version: Count
    current: Task | Stock | Demand | Plan | Zone | None
    refresh: str = Field(description="GET path for the latest authorized state.")


class Problem(Model):
    detail: str


class Health(Model):
    phase: Literal["contract"]
    writes_enabled: Literal[False]
