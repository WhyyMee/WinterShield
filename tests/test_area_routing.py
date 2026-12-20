from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
pytest.importorskip("moto")
pytest.importorskip("boto3")
pytest.importorskip("mangum")
from test_aws_release import app, ORIGIN, COOKIE, token, browser
from test_intake import send, form, decision, request
from backend.wintershield.intake import INBOX, DECIDE, SCENARIO
from backend.wintershield.teams import route, TEAMS, BASES, SHELTERS, SHIFT_SECONDS
from backend.wintershield.geo import haversine_m

DUTY=INBOX+"/duty"

def user(app,name="coordinator"):
    c=TestClient(app,base_url=ORIGIN,headers={"origin":ORIGIN})
    c.cookies.set(COOKIE,token(app,name,sub="sub-"+name,**{"cognito:groups":["coordinator"]}))
    return c

def shift(c,active=True,version=0):
    payload=dict(request_id=str(uuid4()),available=active,expected_version=version)
    result=c.post(DUTY,json=payload)
    assert result.status_code==200,result.text
    return result.json()

def test_distribution_by_zone():
    roster={"shifts":{k:{"until":11} for k in TEAMS}}
    assert len(TEAMS)==5
    pairs=[v for t in TEAMS.values() for v in t["volunteers"]]
    assert len(set(pairs))==len(pairs)==10
    assert {s for t in TEAMS.values() for s in t["shelters"]}==set(SHELTERS)
    for name,t in TEAMS.items():
        assert len(t["volunteers"])==2
        for s in t["shelters"]:
            assert route(s,roster,10)==(name,haversine_m(SHELTERS[s],BASES[name]))
            assert route(s,roster,11)==(None,None)
    assert route("S02",roster,0)==("coordinator-east",2642)

def test_tie_is_stable(monkeypatch):
    monkeypatch.setitem(BASES,"coordinator-west",BASES["coordinator-east"])
    roster={"shifts":{n:{"until":1} for n in ("coordinator-west","coordinator-east")}}
    assert route("S02",roster,0)[0]=="coordinator-east"

def test_queue_and_reassignment(app):
    north,east,central=[user(app,n) for n in ("coordinator","coordinator-east","coordinator-central")]
    nid=send(app)
    path=INBOX+"/"+nid
    assert north.get(INBOX).json()["queued"]==1
    assert north.get(path).status_code==403
    shift(north)
    change=decision(north,nid)
    shift(central)
    assert central.get(path).json()["notice"]["distance_m"]==11487
    shift(east)
    assert east.get(INBOX).json()["pending"][0]["assigned_to"]=="coordinator-east"
    assert north.get(INBOX).json()["pending"]==[]
    assert central.get(path).status_code==403
    assert north.post(DECIDE,json=change).status_code==403
    assert request(north)["requested"]==55
    shift(east,False,1)
    assert central.get(path).status_code==200
    cmd=decision(central,nid)
    assert central.post(DECIDE,json=cmd).status_code==200
    assert request(north)["requested"]==67
    assert central.get(INBOX).json()["recent"][0]["assigned_to"]=="coordinator-central"
    assert north.get(INBOX).json()["recent"]==[]
    assert east.get(INBOX).json()["recent"]==[]

def test_changed_duty_during_commit(app,monkeypatch):
    n,e=user(app),user(app,"coordinator-east")
    shift(n)
    nid=send(app)
    cmd=decision(n,nid)
    original=app.intake.commit
    def race(actions):
        monkeypatch.setattr(app.intake,"commit",original)
        shift(e)
        return original(actions)
    monkeypatch.setattr(app.intake,"commit",race)
    assert n.post(DECIDE,json=cmd).status_code==409
    assert request(n)["requested"]==55 and request(n,"jacket")["requested"]==20
    assert e.get(INBOX).json()["pending"][0]["notification_id"]==nid

def test_shift_permissions_and_retry(app):
    cmd=dict(request_id=str(uuid4()),available=True,expected_version=0)
    a=user(app)
    assert browser(app,"V01").post(DUTY,json=cmd).status_code==403
    assert user(app,"coordinator-other").post(DUTY,json=cmd).status_code==403
    assert a.post(DUTY,json=cmd|{"username":"coordinator-west"}).status_code==422
    first=a.post(DUTY,json=cmd)
    assert first.status_code==200 and first.json()["version"]==1
    assert a.post(DUTY,json=cmd).json()==first.json()
    assert a.post(DUTY,json=cmd|{"available":False}).status_code==409
    assert a.post(DUTY,json=cmd|{"request_id":str(uuid4())}).status_code==409
    assert a.post(DUTY,json=cmd|{"available":1}).status_code==422

def test_roster_five_real_signed_users(app):
    all_users={name:user(app,name) for name in TEAMS}
    for c in all_users.values(): shift(c)
    for team in TEAMS.values(): send(app,form(shelter_id=team["shelters"][1]))
    for name,c in all_users.items():
        data=c.get(INBOX).json()
        assert data["viewer"]==name and len(data["pending"])==1
        assert data["pending"][0]["shelter_id"] in TEAMS[name]["shelters"]
        assert all(t["available"] for t in data["teams"])

def test_simulation_no_write(app):
    a=user(app)
    before=a.get("/v1/board").json()
    ledger=a.get("/v1/ledger").json()
    args=dict(request_id=str(uuid4()),expected_version=before["snapshot_version"],origin_id="O1",hold_back=175,item="blanket")
    assert browser(app,"V04").post(SCENARIO,json=args).status_code==403
    assert a.post(SCENARIO,json=args|{"hold_back":176}).status_code==422
    assert a.post(SCENARIO,json=args|{"expected_version":0}).status_code==409
    assert a.post(SCENARIO,json=args|{"hold_back":0.1}).status_code==422
    response=a.post(SCENARIO,json=args)
    assert response.status_code==200,response.text
    report=response.json()
    assert "draft" not in report and report["status"]=="OPTIMAL"
    assert report["remaining_stock"]==325 and len(report["shelters"])==10
    assert sum(s["optimized_proposed"] for s in report["shelters"])<=325
    assert report==a.post(SCENARIO,json=args).json()
    assert a.get("/v1/board").json()==before and a.get("/v1/ledger").json()==ledger
    z=next(z for z in before["zones"] if z["zone_id"]=="Z02")
    assert z["priority"]==pytest.approx(sum(z["contributions"].values()))
    assert round(z["priority"],2)==70.67
