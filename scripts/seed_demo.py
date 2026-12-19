"""Create a new isolated demo. No previous run or ledger is deleted."""
import argparse
from uuid import uuid4
from backend.wintershield.auth import Actor,DevTokens
from backend.wintershield.baseline import fcfs
from backend.wintershield.planning import load_snapshot
from backend.wintershield.repository import InMemoryRepository
from backend.wintershield.service import Service,demand_id

COORD=Actor(user_id="dispatcher",role="coordinator")


def volunteer(name):
    return Actor(user_id=name,role="volunteer")


def command(version=0,**data):
    return {"request_id":str(uuid4()),"expected_version":version,"reason":"Simulated distribution",**data}


def seed(service,item="blanket"):
    snapshot=load_snapshot(item)
    d=snapshot["scenario"]
    roster={v["volunteer_id"]:{"origin_id":v["origin_id"],"capacity":v["capacity"]} for v in d["volunteers"]}
    routes={o:[sid for sid,edge in row.items() if edge["reachable"]] for o,row in d["reachability"].items()}
    service.execute(COORD,"setup",command(volunteers=roster,routes=routes))
    for stock in d["collection_points"]:
        service.execute(COORD,"stock/adjust",command(origin_id=stock["origin_id"],item=item,
            direction="add",quantity=stock["available"]))
    for r in d["requests"]:
        service.execute(COORD,"requests/revise",command(**{k:r[k] for k in
            ("shelter_id","zone_id","requested","reported_at","item")}))
    lines=[dict(origin_id=t["origin_id"],demand_id=demand_id(t["shelter_id"],item),quantity=t["quantity"])
        for t in fcfs(snapshot)["trips"]]
    return service.execute(COORD,"draft",command(plan_id="demo",lines=lines))["plans"][0]


def serve(item="blanket",check=False):
    svc=Service(InMemoryRepository())
    draft=seed(svc,item)
    print("SIMULATED",item,"draft",draft["plan_id"],"lines",len(draft["lines"]))
    print("Approve with POST /v1/plans/approve",command(draft["version"],plan_id="demo",
          snapshot_version=draft["snapshot_version"]))
    print("Reconciliation",svc.reconcile(COORD))
    if check:
        return
    import uvicorn
    from backend.wintershield.api import create_app
    tokens=DevTokens()
    for user in [COORD]+[volunteer(f"V{i:02}") for i in range(1,16)]:
        print(user.user_id,tokens.issue(user),flush=True)
    uvicorn.run(create_app(service=svc,verifier=tokens),host="127.0.0.1",port=8000)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--item",choices=["blanket","jacket"],default="blanket")
    parser.add_argument("--check",action="store_true",help="Seed, reconcile and exit")
    parser.add_argument("--reset",action="store_true",help="Start a fresh run (also the default)")
    args=parser.parse_args()
    serve(args.item,args.check)
