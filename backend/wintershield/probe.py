"""IAM-only deployment probe. An isolated, fixed partition with no production writes."""
from uuid import NAMESPACE_URL, uuid5

from ortools import __version__
from ortools.sat.python import cp_model

from .durable import DurableService
from scripts.seed_demo import COORD


def probe(client, table, phase):
    if phase not in ("write", "read"):
        raise ValueError("Unknown probe")
    svc = DurableService(client, table, "blanket", namespace="probe-v1")
    payload = dict(request_id=str(uuid5(NAMESPACE_URL, "wintershield/probe-v1")),
                   expected_version=1, reason="Deployment verification in isolated partition",
                   origin_id="O1", item="blanket", direction="add", quantity=1)
    if phase == "write":
        first = svc.execute(COORD, "stock/adjust", payload)
        if svc.execute(COORD, "stock/adjust", payload) != first:
            raise RuntimeError("Idempotency failure")
    report = svc.reconcile(COORD)
    total = sum(x["available"] for x in svc.read(COORD, "stock"))
    if not report["ok"] or report["sequence"] != 2 or total != 501:
        raise RuntimeError("Probe ledger did not reconcile")
    model = cp_model.CpModel()
    x = model.new_int_var(0, 5, "x")
    model.add(2*x <= 7)
    model.maximize(x)
    solver = cp_model.CpSolver()
    solver.parameters.num_workers = 1
    if solver.solve(model) != cp_model.OPTIMAL or solver.value(x) != 3:
        raise RuntimeError("CP-SAT probe failed")
    return dict(phase=phase, isolated=True, available=total, ortools=__version__, **report)
