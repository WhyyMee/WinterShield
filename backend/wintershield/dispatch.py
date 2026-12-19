"""Commands reuse the original public payloads, including requested and reported_at."""
from typing import Literal
from uuid import UUID

from pydantic import Field, AliasChoices, computed_field

from . import models as m


class Revise(m.ReviseRequest):
    requested:m.Count=Field(validation_alias=AliasChoices("requested_total","requested"))
    reported_at:m.Timestamp=Field(validation_alias=AliasChoices("report_time","reported_at"))


class DemandView(m.Demand):
    @computed_field
    @property
    def requested_total(self)->int:
        return self.requested

    @computed_field
    @property
    def report_time(self)->m.AwareDatetime:
        return self.reported_at


class Line(m.Model):
    origin_id:m.Id
    demand_id:m.Id
    quantity:m.Units


class Draft(m.Command):
    plan_id:m.Id
    lines:list[Line]=Field(min_length=1,max_length=90)


class Load(Line):
    task_id:m.Id
    version:m.Units
    item:m.Item
    shelter_id:m.Id
    request_revision:m.Units
    parent_id:m.Id|None
    owner_id:m.Id|None
    status:Literal["OPEN","CLAIMED","IN_TRANSIT","NEEDS_REVIEW","RETURN_PENDING","DELIVERED","RETURNED","VOIDED"]
    collected:bool
    committed:m.Count


class Dispatch(m.Model):
    plan_id:m.Id
    version:m.Units
    snapshot_version:m.Units
    status:Literal["DRAFT","APPROVED"]
    lines:list[Line]
    stock_versions:dict[str,m.Units]
    demand_revisions:dict[str,m.Units]
    demand_versions:dict[str,m.Units]


class Result(m.Model):
    request_id:UUID
    sequence:m.Units
    tasks:list[Load]
    stock:list[m.Stock]
    requests:list[m.Demand]
    plans:list[Dispatch]


class Entry(m.Model):
    actor:m.Id
    role:m.Role
    timestamp:m.AwareDatetime
    reason:m.Reason
    quantity:m.Count
    prior_version:m.Count
    new_version:m.Units
    request_id:UUID
    task_id:m.Id|None
    sequence:m.Units
    action:str
    target:str
    changes:dict[str,dict]


class Failure(m.Model):
    detail:str
    current:dict|None=None


class TaskList(m.Model):
    available_capacity:m.Count|None
    tasks:list[Load]


class Report(m.Model):
    ok:bool
    sequence:m.Count
    problems:list[str]


class Health(m.Model):
    phase:Literal["ledger"]
    writes_enabled:bool


class Roster(m.Model):
    capacity:m.Units
    origin_id:m.Id|None=None


class Setup(m.Command):
    volunteers:dict[m.Id,Roster]
    routes:dict[m.Id,list[m.Id]]|None=None


COORD=("coordinator",)
VOL=("volunteer",)
BOTH=COORD+VOL
# One role policy used by HTTP and by the service when called without HTTP.
COMMANDS={
 "stock/adjust":(COORD,m.AdjustStock,"origin and item"),
 "requests/revise":(COORD,Revise,"shelter and item"),
 "draft":(COORD,Draft,"new draft"),
 "setup":(COORD,Setup,"new run"),
 "plans/approve":(COORD,m.Approve,"draft plan"),
 "tasks/claim":(VOL,m.TaskCommand,"task"),
 "tasks/release":(VOL,m.TaskCommand,"task"),
 "tasks/pickup":(VOL,m.TaskCommand,"task"),
 "tasks/handoff":(VOL,m.Handoff,"task"),
 "tasks/return":(BOTH,m.TaskCommand,"task"),
 "tasks/confirm-return":(COORD,m.ConfirmReturn,"task"),
 "tasks/resolve":(COORD,m.ResolveLoad,"task"),
 "tasks/void":(COORD,m.TaskCommand,"task"),
}
READS={"stock":COORD,"requests":COORD,"plans":COORD,"tasks":BOTH,"task":BOTH,
       "reconcile":COORD,"ledger":COORD,"events":COORD}
