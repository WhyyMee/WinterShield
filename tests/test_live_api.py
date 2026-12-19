"""Exercise the live ASGI app with signed access tokens and real command bodies."""
import asyncio
import json
from uuid import uuid4

import httpx
import pytest
from backend.wintershield.api import app,create_app
from backend.wintershield.auth import DevTokens,CognitoVerifier,InvalidToken
from backend.wintershield.dispatch import COMMANDS,Entry
from backend.wintershield.service import demand_id,Error
from scripts.export_contract import ROOT
from scripts.seed_demo import COORD as C,volunteer,command as cmd

V,W=volunteer("V0"),volunteer("V1")
A=demand_id("A","blanket")
TS="2026-12-18T12:00:00+05:30"


@pytest.fixture
def http(svc):
    signer=DevTokens()
    api=create_app(service=svc,verifier=signer)
    def request(path,actor=None,data=None):
        headers={}
        if actor is not None:
            token=actor if isinstance(actor,str) else signer.issue(actor)
            headers={"Authorization":"Bearer "+token}
        async def run():
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=api),base_url="http://test") as client:
                if data is None:
                    return await client.get("/v1/"+path,headers=headers)
                return await client.post("/v1/"+path,json=data,headers=headers)
        return asyncio.run(run())
    return request


def payload(path):
    if path=="requests/revise":
        return cmd(shelter_id="A",zone_id="Z",item="blanket",requested=30,reported_at=TS)
    if path=="stock/adjust":
        return cmd(origin_id="O",item="blanket",direction="add",quantity=50)
    if path=="plans/approve":
        return cmd(1,plan_id="demo",snapshot_version=1)
    if path=="zones/review":
        return cmd(1,zone_id="Z",score=50,valid_until=TS)
    if path=="zones/vulnerability":
        return cmd(1,zone_id="Z",vulnerability=.3)
    if path=="plans/preview":
        return cmd(1,item="blanket",purpose="initial")
    extras={"tasks/resolve":dict(destination_request_id=A,destination_version=1,quantity=10),
            "tasks/handoff":dict(request_revision=1,accepted=10),
            "tasks/confirm-return":dict(origin_id="O",received=10)}
    return cmd(1,task_id="missing",**extras.get(path,{}))


def test_spec_matches_routes():
    spec=json.loads((ROOT/"docs/openapi.json").read_text(encoding="utf-8"))
    actual={(r.path,method.lower()) for r in app.routes if hasattr(r,"methods") and r.include_in_schema
            for method in r.methods}
    assert actual=={(p,m) for p,methods in spec["paths"].items() for m in methods}
    assert app.openapi()==spec


@pytest.mark.parametrize("path",["stock/adjust","requests/revise","plans/approve","tasks/claim","tasks/release",
    "tasks/pickup","tasks/handoff","tasks/void","tasks/resolve","tasks/return","tasks/confirm-return",
    "zones/review","zones/vulnerability","plans/preview"])
def test_role_matrix_live(http,svc,path):
    body=payload(path)
    assert http(path,None,body).status_code==401
    assert http(path,"invalid",body).status_code==401
    for actor in (V,C):
        allowed=path=="tasks/return" or (actor==V)==(path in ("tasks/claim","tasks/release","tasks/pickup","tasks/handoff"))
        if not allowed:
            assert http(path,actor,body).status_code==403
            if path in COMMANDS:
                with pytest.raises(Error) as exc:
                    svc.execute(actor,path,body)
                assert exc.value.status==403
        else:
            if path=="plans/preview":
                assert http(path,actor,body).status_code==409  # version 1 on an empty ledger
            elif path.startswith("zones/"):
                assert http(path,actor,body).status_code==501
            for field in ("request_id","expected_version"):
                assert http(path,actor,{k:v for k,v in body.items() if k!=field}).status_code==422


@pytest.mark.parametrize("path",["stock","requests","ledger","events/"+str(uuid4()),"reconcile",
                                "tasks","tasks/missing","board","plans/missing"])
def test_role_matrix_reads(svc,http,path):
    svc.execute(C,"setup",cmd(volunteers={"V0":{"capacity":30}}))
    assert http(path).status_code==401
    assert http(path,C).status_code==(501 if path=="board" else 404 if "missing" in path else 200)
    assert http(path,V).status_code==({"tasks":200,"tasks/missing":404}.get(path,403))


def test_every_endpoint_replays_and_is_audited(svc,http):
    exercised=set()
    def post(path,who,data):
        before=len(svc.repo.ledger())
        first=http(path,who,data)
        assert first.status_code==200,first.text
        assert http(path,who,data).json()==first.json()
        entries=svc.repo.ledger()
        assert len(entries)==before+1
        entry=Entry.model_validate(entries[-1])
        assert entry.action==path and entry.actor==who.user_id
        assert entry.new_version==entry.prior_version+1
        assert str(entry.request_id)==data["request_id"]
        assert entry.task_id==data.get("task_id")
        assert http("events/"+data["request_id"],C).json()==[entries[-1]]
        assert http("reconcile",C).json()["ok"]
        exercised.add(path)
        return first.json()

    svc.execute(C,"setup",cmd(volunteers={"V0":{"capacity":30},"V1":{"capacity":30}}))
    post("stock/adjust",C,payload("stock/adjust"))
    post("requests/revise",C,payload("requests/revise"))
    p=svc.execute(C,"draft",cmd(plan_id="demo",lines=[dict(origin_id="O",demand_id=A,quantity=q)
        for q in (10,20)]))["plans"][0]
    loads=post("plans/approve",C,cmd(p["version"],plan_id="demo",snapshot_version=p["snapshot_version"]))["tasks"]
    t,spare=sorted(loads,key=lambda row:-row["quantity"])
    def step(t,op,who,**kw):
        result=post("tasks/"+op,who,cmd(t["version"],task_id=t["task_id"],**kw))
        return next(r for r in result["tasks"] if r["task_id"]==t["task_id"])
    step(spare,"void",C)
    claim=cmd(t["version"],task_id=t["task_id"])
    t=post("tasks/claim",V,claim)["tasks"][0]
    loser=http("tasks/claim",W,{**claim,"request_id":str(uuid4())})
    assert loser.status_code==409 and loser.json()["current"]["status"]=="CLAIMED"
    assert http("tasks/"+t["task_id"],W).status_code==403
    for op in ("release","pickup","handoff","return"):
        path="tasks/"+op
        data={**payload(path),"task_id":t["task_id"],"expected_version":t["version"]}
        assert http(path,W,data).status_code==403
        with pytest.raises(Error) as exc:
            svc.execute(W,path,data)
        assert exc.value.status==403
    t=step(t,"release",V)
    t=step(t,"claim",V)
    t=step(t,"pickup",V)
    for op in ("handoff","return"):
        assert http("tasks/"+op,W,{**payload("tasks/"+op),"task_id":t["task_id"],
            "expected_version":t["version"]}).status_code==403
    d=svc.repo.get("D#"+A)
    t=step(t,"resolve",C,destination_request_id=A,destination_version=d["version"],quantity=20)
    step(t,"handoff",V,accepted=10,request_revision=1)
    child=next(r for r in http("tasks",V).json()["tasks"] if r["status"]=="NEEDS_REVIEW")
    pending=step(child,"return",C)
    step(pending,"confirm-return",C,received=10,origin_id="O")
    assert exercised=={k for k in COMMANDS if "/" in k}
    assert http("tasks/claim",V,claim).json()["tasks"][0]["status"]=="CLAIMED"
    assert http("ledger",C).json()==svc.repo.ledger()
    assert http("stock",C).json()[0]["available"]==40


def test_reject_expired_or_other_issuer():
    signer=DevTokens()
    for bad in [signer.issue(V,-10),DevTokens().issue(V),"unsigned"]:
        with pytest.raises(InvalidToken):
            signer.verify(bad)
    with pytest.raises(InvalidToken):
        CognitoVerifier().verify("unsigned")
    for groups in ([],["volunteer","coordinator"]):
        def verified(token,groups=groups):
            return {"sub":"V0","cognito:groups":groups,"token_use":"access"}
        with pytest.raises(InvalidToken):
            CognitoVerifier(verified).verify("fixture")


def test_demand_aliases_and_stale_api(svc,http):
    body=payload("requests/revise")
    body["requested_total"]=body.pop("requested")
    body["report_time"]=body.pop("reported_at")
    assert http("requests/revise",C,body).status_code==200
    view=http("requests",C).json()[0]
    assert view["requested_total"]==30 and view["report_time"]==TS
    stale=http("requests/revise",C,{**body,"request_id":str(uuid4())})
    assert stale.status_code==409 and stale.json()["current"]["version"]==1


def test_negative_and_fractional_demand_and_handoff(http):
    for q in [-5,1.5,True]:
        assert http("requests/revise",C,{**payload("requests/revise"),"requested":q}).status_code==422
        assert http("tasks/handoff",V,{**payload("tasks/handoff"),"accepted":q}).status_code==422
