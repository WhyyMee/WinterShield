"""Cloud-only NGO requests against an isolated DynamoDB table and signed test actors."""
from uuid import uuid4
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

pytest.importorskip("moto")
pytest.importorskip("boto3")
pytest.importorskip("mangum")
from test_aws_release import app, browser, ORIGIN, TABLE, command
from backend.wintershield.intake import INBOX, PUBLIC, DECIDE
from scripts.export_intake import render


@pytest.fixture(autouse=True)
def on_shift(app):
    # The original intake tests run with a single coordinator covering Delhi.
    r = browser(app).post(INBOX+"/duty",json=dict(request_id=str(uuid4()),expected_version=0,available=True))
    assert r.status_code == 200, r.text


def form(**changes):
    return dict(organization="Delhi Relief Group", contact="team@example.org", shelter_id="S02",
                request_id=str(uuid4()),expected_version=0,blanket=12,jacket=7) | changes


def send(app, data=None):
    data = data or form()
    response = TestClient(app,base_url=ORIGIN).post(PUBLIC,json=data,headers={"origin":ORIGIN})
    assert response.status_code == 200, response.text
    assert response.json()=={"reference":data["request_id"]}
    return data["request_id"]


def decision(coord, nid, action="accept"):
    impacts = coord.get(INBOX+"/"+nid).json()["changes"]
    return dict(request_id=str(uuid4()),notification_id=nid,expected_version=1,decision=action,
                demand_versions={i["item"]:i["version"] for i in impacts})


def request(coord,item="blanket"):
    requests = coord.get("/v1/requests",headers={"x-ws-item":item}).json()
    return next(r for r in requests if r["shelter_id"]=="S02")


def test_request_page_public_and_schema(app):
    public = TestClient(app,base_url=ORIGIN)
    assert 'href="/request">Request</a>' in public.get("/").text
    assert 'NGO request' in public.get("/request").text
    assert Path("docs/intake.json").read_text()==render()
    spec = browser(app).get('/openapi.json').json()
    assert spec["paths"][INBOX]["get"]["x-roles"]==["coordinator"]
    assert spec["paths"][PUBLIC]["post"]["x-roles"]==["public"]


def test_accept_both_with_retries_and_reconciliation(app):
    a = browser(app)
    before = {i:request(a,i) for i in ["blanket","jacket"]}
    stock = a.get("/v1/stock").json()
    data=form()
    rid=send(app,data)
    assert send(app,data)==rid
    inbox=a.get(INBOX).json()
    assert len(inbox["pending"])==1 and "contact" not in inbox["pending"][0]
    assert a.get(INBOX+"/"+rid).json()["contact"]==data["contact"]
    assert request(a)==before["blanket"]
    cmd=decision(a,rid)
    response=a.post(DECIDE,json=cmd)
    assert response.status_code==200,response.text
    assert a.post(DECIDE,json=cmd).json()==response.json()
    assert a.post(DECIDE,json=cmd|{"request_id":str(uuid4())}).status_code==409
    assert a.get(INBOX).json()["pending"]==[]
    assert send(app,data)==rid
    assert a.get(INBOX).json()["recent"][0]["status"]=="accepted"
    assert a.get("/v1/stock").json()==stock
    for item, old in before.items():
        new=request(a,item)
        assert new["revision"]==old["revision"]+1
        assert new["delivered"]==old["delivered"]
        assert new["requested"]==old["requested"]+data[item]
        assert new["outstanding"]==old["outstanding"]+data[item]
        h={"X-WS-Item":item}
        assert a.get("/v1/reconcile",headers=h).json()["ok"]
        events=a.get("/v1/ledger",headers=h).json()
        assert events[-1]["action"]=="ngo/accept" and events[-1]["quantity"]==data[item]
        assert data["contact"] not in str(events)
        assert rid in events[-1]["reason"]
        board=a.get("/v1/board",headers=h).json()
        assert next(r for r in board["requests"] if r["shelter_id"]=="S02")["outstanding"]==new["outstanding"]


def test_reject_does_not_change_ledgers(app):
    a=browser(app)
    before=a.get("/v1/ledger").json()
    nid=send(app)
    cmd=decision(a,nid,"reject")
    assert a.post(DECIDE,json=cmd).json()["status"]=="rejected"
    assert a.post(DECIDE,json=cmd).json()["status"]=="rejected"
    assert a.post(DECIDE,json=cmd|{"decision":"accept"}).status_code==409
    assert a.get("/v1/ledger").json()==before
    assert a.get(INBOX+"/"+nid).status_code==409


@pytest.mark.parametrize("change",[{"blanket":-1},{"blanket":0,"jacket":0},{"jacket":1.5},{"jacket":True},
   {"blanket":10001},{"expected_version":1},{"status":"accepted"},{"organization":" "},
   {"contact":"bad"},{"shelter_id":"S99"},{"role":"coordinator"}])
def test_invalid_intake(app, change):
    assert browser(app).post(PUBLIC,json=form(**change)).status_code==422
    assert browser(app).get(INBOX).json()["pending"]==[]


def test_origin_size_and_type(app):
    c=TestClient(app,base_url=ORIGIN)
    assert c.post(PUBLIC,json=form()).status_code==403
    assert c.post(PUBLIC,json=form(),headers={"origin":"https://invalid.example"}).status_code==403
    assert c.post(PUBLIC,content="bad",headers={"origin":ORIGIN}).status_code==415
    assert c.post(PUBLIC,json={"note":"x"*4100},headers={"origin":ORIGIN}).status_code==413
    assert c.get(PUBLIC).status_code==405


@pytest.mark.parametrize("identity",[None,"V01","V04"])
def test_only_coord_can_list_review_decide(app, identity):
    nid=send(app)
    c=browser(app,identity) if identity else TestClient(app,base_url=ORIGIN,headers={"origin":ORIGIN})
    code=403 if identity else 401
    assert c.get(INBOX).status_code==code
    assert c.get(INBOX+"/"+nid).status_code==code
    assert c.post(DECIDE,json=decision(browser(app),nid)).status_code==code


def test_stale_second_item_is_atomic(app):
    a=browser(app)
    nid=send(app)
    payload=decision(a,nid)
    old=request(a)
    other=request(a,'jacket')
    response=a.post('/v1/requests/revise',headers={"X-WS-Item":"jacket"},json=command(other["version"],
        requested=other["requested"]+2,item="jacket",zone_id="Z02",shelter_id="S02",reported_at=other["reported_at"]))
    assert response.status_code==200,response.text
    assert a.post(DECIDE,json=payload).status_code==409
    assert request(a)==old
    assert len(a.get(INBOX).json()["pending"])==1
    assert a.post(DECIDE,json=decision(a,nid)).status_code==200
    assert request(a,"jacket")["requested"]==other["requested"]+9


def test_jackets_only_and_version_fence(app):
    a=browser(app)
    current=request(a)
    nid=send(app,form(blanket=0))
    payload=decision(a,nid)
    assert a.post(DECIDE,json=payload|{"expected_version":2}).status_code==409
    assert a.post(DECIDE,json=payload|{"demand_versions":{}}).status_code==409
    assert a.post(DECIDE,json=payload).status_code==200
    assert request(a)==current


def test_rate_and_key_reuse(app):
    a=browser(app)
    payload=form()
    send(app,payload)
    assert a.post(PUBLIC,json=payload|{"jacket":13}).status_code==409
    for _ in range(5):send(app)
    assert a.post(PUBLIC,json=form()).status_code==429
    assert send(app,payload)==payload["request_id"]


def test_active_tasks_need_review_without_moving_stock(app):
    a=browser(app)
    draft=a.post("/v1/plans/preview",json=command(1,item="blanket",purpose="initial")).json()["draft"]
    approval=a.post("/v1/plans/approve",json=command(draft["version"],plan_id=draft["plan_id"],snapshot_version=draft["snapshot_version"]))
    assert approval.status_code==200
    before=a.get("/v1/stock").json()
    nid=send(app,form(jacket=0))
    assert a.get(INBOX+"/"+nid).json()["changes"][0]["reviewing"]>0
    assert a.post(DECIDE,json=decision(a,nid)).status_code==200
    assert a.get("/v1/stock").json()==before
    assert a.get("/v1/reconcile").json()["ok"]
    tasks=a.get("/v1/tasks").json()["tasks"]
    assert {t["status"] for t in tasks if t["shelter_id"]=="S02"}=={"NEEDS_REVIEW"}
    assert {t["status"] for t in tasks if t["shelter_id"]!="S02"}=={"OPEN"}


def test_gateway_submission_review_and_decision(app, monkeypatch):
    import asyncio
    import json
    from test_aws_release import cloud, token, COOKIE
    monkeypatch.setattr(cloud, "runtime", lambda: app)
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    def invoke(path, data=None, signed=False):
        method = "POST" if data else "GET"
        event = dict(version="2.0", rawPath=path, rawQueryString="", routeKey="$default",
                     headers={"host": ORIGIN.split("//")[1], "origin": ORIGIN, "content-type": "application/json"},
                     requestContext={"http":{"method":method,"path":path,"sourceIp":"192.0.2.1"}})
        if signed:
            event["cookies"] = [COOKIE+"="+token(app)]
        if data:
            event["body"] = json.dumps(data)
        return cloud.handler(event, None)
    try:
        assert invoke("/request")["statusCode"] == 200
        rid = json.loads(invoke(PUBLIC, form())["body"])["reference"]
        assert invoke(INBOX)["statusCode"] == 401
        assert json.loads(invoke(INBOX, signed=True)["body"])["pending"][0]["notification_id"] == rid
        cmd = decision(browser(app), rid)
        accepted = invoke(DECIDE, cmd, signed=True)
        assert json.loads(accepted["body"])["status"] == "accepted"
        assert invoke(DECIDE, cmd, signed=True)["body"] == accepted["body"]
        assert request(browser(app))["requested"] == 67
    finally:
        loop.close()
        asyncio.set_event_loop(None)
