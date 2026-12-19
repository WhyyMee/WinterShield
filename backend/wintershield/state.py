"""Single legal transition table and independent conservation / replay checks."""
from collections import Counter
from . import models as m
from .dispatch import Load,Dispatch

# (action, source states, allowed destination states). Absence means deny.
TRANSITIONS={
 "approve":(set(),{"OPEN"}),
 "split":(set(),{"NEEDS_REVIEW","VOIDED"}),
 "claim":({"OPEN"},{"CLAIMED"}),
 "release":({"CLAIMED"},{"OPEN"}),
 "pickup":({"CLAIMED"},{"IN_TRANSIT"}),
 "revise":({"OPEN","CLAIMED","IN_TRANSIT","NEEDS_REVIEW"},{"VOIDED","NEEDS_REVIEW"}),
 "resolve":({"NEEDS_REVIEW","IN_TRANSIT"},{"OPEN","CLAIMED","IN_TRANSIT"}),
 "handoff":({"IN_TRANSIT"},{"DELIVERED"}),
 "return":({"IN_TRANSIT","NEEDS_REVIEW"},{"RETURN_PENDING"}),
 "confirm-return":({"RETURN_PENDING"},{"RETURNED"}),
 "void":({"OPEN","CLAIMED","NEEDS_REVIEW"},{"VOIDED"}),
}
ACTIVE={"CLAIMED","IN_TRANSIT","NEEDS_REVIEW","RETURN_PENDING"}
RESERVED={"OPEN","CLAIMED","NEEDS_REVIEW"}


def stock_id(origin,item):
    return f"S#{origin}#{item}"


def occupied(rows,user):
    return sum(t["quantity"] for k,t in rows.items() if k.startswith("T#")
        and t["owner_id"]==user and t["status"] in ACTIVE)


def verify(rows):
    """Recompute buckets and needs independently from task custody."""
    totals=Counter()
    commitments=Counter()
    deliveries=Counter()
    roster=rows.get("CONFIG",{}).get("volunteers",{})
    for k,t in rows.items():
        if not k.startswith("T#"):
            continue
        Load.model_validate(t)
        key=stock_id(t["origin_id"],t["item"])
        did=t["demand_id"]
        demand=rows["D#"+did]
        status=t["status"]
        q=t["quantity"]
        owner=t["owner_id"]
        if key not in rows or t["item"]!=demand["item"] or t["shelter_id"]!=demand["shelter_id"]:
            raise ValueError("Missing or inconsistent task reference")
        if owner is not None and owner not in roster:
            raise ValueError("Unknown owner")
        if status in ("OPEN","VOIDED") and owner is not None:
            raise ValueError("Unexpected owner")
        if (status=="CLAIMED" or t["collected"]) and owner is None:
            raise ValueError("Missing owner")
        if status!="NEEDS_REVIEW" and t["collected"]!=(status in {"IN_TRANSIT","RETURN_PENDING","DELIVERED","RETURNED"}):
            raise ValueError("Invalid custody state")
        if status in ("OPEN","CLAIMED","IN_TRANSIT"):
            if t["request_revision"]!=demand["revision"] or t["committed"]!=q:
                raise ValueError("Stale active load")
        elif status=="NEEDS_REVIEW":
            if t["committed"]>q or (not t["collected"] and t["committed"]!=q):
                raise ValueError("Bad review quantity")
        elif t["committed"]:
            raise ValueError("Inactive commitment")
        commitments[did]+=t["committed"]
        if status=="DELIVERED":
            deliveries[did]+=q
            totals[key,"delivered"]+=q
        elif status in ACTIVE|{"OPEN"}:
            totals[key,"in_transit" if t["collected"] else "reserved"]+=q
    for k,r in rows.items():
        if k.startswith("S#"):
            m.Stock.model_validate(r)
            for bucket in ("reserved","in_transit","delivered"):
                if totals[k,bucket]!=r[bucket]:
                    raise ValueError(f"{k} {bucket} differs from custody")
        elif k.startswith("D#"):
            m.Demand.model_validate(r)
            did=r["demand_id"]
            if commitments[did]!=r["committed"] or deliveries[did]!=r["delivered"]:
                raise ValueError(f"{did} demand mismatch")
        elif k.startswith("P#"):
            Dispatch.model_validate(r)
    for user,profile in roster.items():
        if occupied(rows,user)>profile["capacity"]:
            raise ValueError("Capacity exceeded")


def replay(events):
    state={}
    seen=set()
    for seq,e in enumerate(events,1):
        if seq!=e["sequence"] or e["request_id"] in seen:
            raise ValueError("Out of order or repeated event")
        seen.add(e["request_id"])
        for key,row in e["changes"].items():
            if row["version"]!=state.get(key,{}).get("version",0)+1:
                raise ValueError("Version gap in ledger")
            state[key]=row.copy()
        if e["new_version"]!=state[e["target"]]["version"] or e["prior_version"]+1!=e["new_version"]:
            raise ValueError("Target version mismatch")
    return state
