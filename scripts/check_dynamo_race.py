"""Local emulator only. Use one fresh partition to reproduce a concurrent cold start and claim."""
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

from scripts.check_dynamo_local import client
from scripts.seed_demo import COORD, command, volunteer
from backend.wintershield.durable import DurableService
from backend.wintershield.service import Error, demand_id


def check():
    db = client()
    namespace = "race-" + uuid4().hex
    gate = Barrier(2, timeout=15)

    def start(_):
        gate.wait()
        return DurableService(db, "WinterShieldLocal", "blanket", namespace=namespace)

    with ThreadPoolExecutor(2) as pool:
        services = list(pool.map(start, range(2)))
        svc = services[0]
        assert svc.reconcile(COORD) == {"ok":True,"sequence":1,"problems":[]}
        plan = svc.execute(COORD, "draft", command(plan_id="race", lines=[
            dict(origin_id="O1", demand_id=demand_id("S01","blanket"),quantity=1)
        ]))["plans"][0]
        task = svc.execute(COORD,"plans/approve",command(1,plan_id="race",
            snapshot_version=plan["snapshot_version"]))["tasks"][0]

        def claim(i):
            gate.wait()
            try:
                services[i].execute(volunteer(["V01","V04"][i]), "tasks/claim",
                                    command(1,task_id=task["task_id"]))
                return 200
            except Error as exc:
                assert exc.body["current"]["status"]=="CLAIMED"
                return exc.status

        codes = sorted(pool.map(claim,range(2)))
    report = svc.reconcile(COORD)
    print("Cold start and contested claim", codes, report)
    assert codes == [200,409] and report["sequence"]==4 and report["ok"]


if __name__=="__main__":
    check()
