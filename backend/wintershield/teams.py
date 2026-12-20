"""Duty roster and straight-line assignment from simulated area bases.

For every pending request the current roster is authoritative. No active
shift means queued. A change of shift immediately changes the next read.
A conditional write of the same roster version fences every decision.
"""
from datetime import datetime, timezone
from pydantic import UUID4, StrictBool
from . import models as m
from .geo import haversine_m
from .planning import ROOT, read_json
from .dispatch import COORD
from .service import authorize, require, digest, Error

SCENARIO = read_json(ROOT / "data/delhi_scenario.json")
SHELTERS = {s["shelter_id"]:s for s in SCENARIO["shelters"]}
TEAMS = {t["username"]:t for t in read_json(ROOT / "config/teams.json")}
BASES = {name: {axis: sum(SHELTERS[s][axis] for s in team["shelters"])/len(team["shelters"])
                for axis in ("lat","lon")} for name,team in TEAMS.items()}
SHIFT_SECONDS = 8*3600


class Team(m.Model):
    username: str
    area: str
    shelters: list[str]
    volunteers: list[str]
    available: bool
    until: str | None
    version: int
    lat: float
    lon: float


class Shift(m.Model):
    request_id: UUID4
    expected_version: m.Count
    available: StrictBool


def identity(actor):
    authorize(actor, COORD)
    name = getattr(actor,"username",None)
    require(name in TEAMS, "This account is not on the area roster.", code=403)
    return name


def team_info(name, roster, now):
    entry = roster["shifts"].get(name,{})
    end = entry.get("until",0)
    return Team(**TEAMS[name], **BASES[name], available=end>now, version=entry.get("version",0),
                until=datetime.fromtimestamp(end,timezone.utc).isoformat() if end>now else None)


def route(shelter_id, roster, now):
    candidates = ((haversine_m(SHELTERS[shelter_id], BASES[name]),name)
                  for name in TEAMS if roster["shifts"].get(name,{}).get("until",0)>now)
    distance, owner = min(candidates, default=(None,None))
    return owner, distance


def duty(store):
    return store._fetch("DUTY") or {"revision":0, "shifts":{}}


def guard(store, roster):
    previous = roster["revision"]
    return store._put("DUTY",dict(roster,revision=previous+1),previous)


def change_shift(service, actor, cmd, now):
    name = identity(actor)
    key = "SHIFT#" + str(cmd.request_id)
    fingerprint = digest([name,actor.user_id,cmd.model_dump(mode="json")])
    for _ in range(5):
        saved = service.store._fetch(key)
        if saved:
            require(saved["fingerprint"]==fingerprint, "Shift request ID already used.")
            return Team.model_validate(saved["team"])
        roster = duty(service.store)
        old = team_info(name,roster,now)
        if old.version != cmd.expected_version:
            if service.store._fetch(key):
                continue
            raise Error(409,"Duty status changed. Refresh before changing it again.")
        roster["shifts"][name] = {"until":now+SHIFT_SECONDS if cmd.available else 0,
                                  "version":old.version+1}
        result = team_info(name,roster,now)
        audit = {"team":result.model_dump(), "at":now,"actor":actor.user_id,
                 "fingerprint":fingerprint,"prior_version":old.version,"request_id":str(cmd.request_id)}
        if service.commit([guard(service.store, roster),service.store._put(key,audit)]):
            return result
    raise Error(409,"Duty status changed. Refresh and retry.")
