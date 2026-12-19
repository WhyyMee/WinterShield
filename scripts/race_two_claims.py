"""Race two registered volunteers on an eligible frozen-scenario pickup."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import json

from backend.wintershield.repository import InMemoryRepository
from backend.wintershield.service import Error,Service
from scripts.seed_demo import seed,COORD,volunteer,command


def race():
    svc=Service(InMemoryRepository())
    draft=seed(svc)
    result=svc.execute(COORD,"plans/approve",command(draft["version"],plan_id=draft["plan_id"],
                       snapshot_version=draft["snapshot_version"]))
    task=min(result["tasks"],key=lambda t:t["quantity"])
    roster=svc.repo.get("CONFIG")["volunteers"]
    users=[volunteer(uid) for uid,v in roster.items() if
           v["origin_id"]==task["origin_id"] and v["capacity"]>=task["quantity"]][:2]
    if len(users)!=2:
        raise RuntimeError("No eligible pair")
    gate=Barrier(2,timeout=10)
    def claim(actor):
        data=command(task["version"],task_id=task["task_id"])
        gate.wait()
        try:
            return actor.user_id,200,svc.execute(actor,"tasks/claim",data)
        except Error as exc:
            return actor.user_id,exc.status,exc.body
    with ThreadPoolExecutor(2) as pool:
        results=list(pool.map(claim,users))
    assert sorted(x[1] for x in results)==[200,409]
    assert svc.reconcile(COORD)["ok"]
    return results


if __name__=="__main__":
    print(json.dumps(race(),indent=2))
