"""Deterministic replay fixtures via Phase 2 commands. Never target a live store."""

from backend.wintershield.planning import load_snapshot
from backend.wintershield.repository import InMemoryRepository
from backend.wintershield.service import Service, demand_id
from scripts.seed_demo import COORD, command, seed, volunteer


def scenario(item, case):
    svc = Service(InMemoryRepository())
    seed(svc, item)
    if case == "planning":
        return svc
    if case not in ("reduction", "cancellation"):
        raise ValueError("Expected planning, reduction or cancellation")
    d = load_snapshot(item)["scenario"]
    # A single dispatch from the real fixture. All other free stock remains plannable.
    qty = 30 if item == "blanket" else 18
    batch = [
        ("O1", "S01", qty),
        ("O2", "S03", 10),
        ("O3", "S04", 10),
        ("O3", "S08", 10),
    ]
    lines = [
        {"origin_id": o, "demand_id": demand_id(s, item), "quantity": q}
        for o, s, q in batch
    ]

    def send(who, op, **kw):
        return svc.execute(who, op, command(**kw))

    p = send(COORD, "draft", plan_id="wave", lines=lines)["plans"][0]
    loads = send(
        COORD,
        "plans/approve",
        version=1,
        plan_id="wave",
        snapshot_version=p["snapshot_version"],
    )["tasks"]
    by_id = {t["shelter_id"]: t for t in loads}

    def step(sid, vid, op, **args):
        t = by_id[sid]
        by_id[sid] = send(
            volunteer(vid),
            "tasks/" + op,
            version=t["version"],
            task_id=t["task_id"],
            **args,
        )["tasks"][0]

    for sid, vid in [("S03", "V02"), ("S04", "V03"), ("S01", "V01")]:
        step(sid, vid, "claim")
    step("S03", "V02", "pickup")
    step("S03", "V02", "handoff", accepted=10, request_revision=1)
    if case == "reduction":
        step("S01", "V01", "pickup")
        demand = svc.repo.get("D#" + demand_id("S01", item))
        send(
            COORD,
            "requests/revise",
            version=demand["version"],
            item=item,
            zone_id="Z01",
            shelter_id="S01",
            requested=qty - 10,
            reported_at=d["as_of"],
        )
    else:
        step("S01", "V01", "release")
    if not svc.reconcile(COORD)["ok"]:
        raise ValueError("Broken fixture")
    return svc
