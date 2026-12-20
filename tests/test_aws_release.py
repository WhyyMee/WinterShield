"""End-to-end AWS entry with Moto, signed test identities and a simulated HTTP API v2 envelope."""
import asyncio
import base64
import hashlib
import json
import time
from urllib.parse import parse_qs, urlparse
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient

boto3 = pytest.importorskip("boto3")
moto = pytest.importorskip("moto")
pytest.importorskip("mangum")
pytest.importorskip("cryptography")
from cryptography.hazmat.primitives.asymmetric import rsa
from types import SimpleNamespace

from backend.wintershield import cloud
from backend.wintershield.cloud_auth import Cognito, COOKIE, FLOW
from backend.wintershield.auth import InvalidToken
from backend.wintershield.durable import DurableService
from scripts.seed_demo import command, COORD

ORIGIN = "https://example.execute-api.ap-south-1.amazonaws.com"
TABLE = "WinterShield"
KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)


@pytest.fixture()
def app(monkeypatch):
    with moto.mock_aws():
        client = boto3.client("dynamodb", region_name="ap-south-1", aws_access_key_id="testing",
                              aws_secret_access_key="testing")
        client.create_table(TableName=TABLE, BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName":"PK","KeyType":"HASH"},{"AttributeName":"SK","KeyType":"RANGE"}],
            AttributeDefinitions=[{"AttributeName":x,"AttributeType":"S"} for x in ("PK","SK")])
        auth = Cognito("ap-south-1","testpool","testclient","https://login.example.org",ORIGIN)
        monkeypatch.setattr(auth.keys,"get_signing_key_from_jwt", lambda token:SimpleNamespace(key=KEY.public_key()))
        yield cloud.Cloud(client,TABLE,auth)


def token(app, user="coordinator", **changes):
    now = int(time.time())
    claims = {"iat":now,"exp":now+1200,"iss":app.auth.issuer,"sub":"test-subject-id","username":user,
              "client_id":app.auth.client_id,"scope":"openid","token_use":"access",
              "cognito:groups":["coordinator" if user=="coordinator" else "volunteer"]}
    return jwt.encode(claims|changes, KEY, algorithm="RS256", headers={"kid":"one"})


def browser(app, user="coordinator", **headers):
    t = TestClient(app, base_url=ORIGIN, headers={"origin":ORIGIN,**headers})
    t.cookies.set(COOKIE,token(app,user))
    return t


def donation():
    return command(1,origin_id="O1",item="blanket",direction="add",quantity=11)


@pytest.mark.parametrize("claims",[
    {"exp":1},{"iss":"https://other.example"},{"client_id":"unknown"},{"token_use":"id"},
    {"cognito:groups":["coordinator","volunteer"]},{"cognito:groups":[]},
    {"cognito:groups":["volunteer"],"username":"V16"},{"scope":"other"},{"aud":"other"},
])
def test_bad_identity_rejected_before_storage(app,claims):
    with pytest.raises(InvalidToken):
        app.auth.verify(token(app,**claims))
    assert app.client.scan(TableName=TABLE)["Count"] == 0


def test_jwt_signature(app):
    signed = token(app)
    forged = signed.split(".")
    forged[2] = ("a" if forged[2][0] != "a" else "b") + forged[2][1:]
    with pytest.raises(InvalidToken):
        app.auth.verify(".".join(forged))


def test_cookie_login_and_logout(app,monkeypatch):
    anon = TestClient(app, base_url=ORIGIN,follow_redirects=False)
    assert anon.get("/v1/board").status_code == 401
    assert anon.get("/").status_code == 200
    r = anon.get("/auth/login")
    state, verifier = anon.cookies[FLOW].split(".")
    query = parse_qs(urlparse(r.headers["location"]).query)
    assert query["state"] == [state] and query["code_challenge_method"] == ["S256"]
    assert query["code_challenge"] == [base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")]
    assert anon.get("/auth/callback?code=test&state=bad").status_code == 401

    async def exchange(self, url, data):
        assert data["code_verifier"] == verifier and data["redirect_uri"] == ORIGIN+"/auth/callback"
        return SimpleNamespace(status_code=200,json=lambda:{"access_token":token(app)})

    class OAuthStub:
        async def __aenter__(self):
            return self
        async def __aexit__(self, *args):
            return False
        post = exchange

    monkeypatch.setattr(cloud.httpx, "AsyncClient", lambda **_: OAuthStub())
    response = anon.get("/auth/callback?code=test&state="+state)
    assert response.status_code == 303
    assert "HttpOnly" in response.headers["set-cookie"] and "Secure" in response.headers["set-cookie"]
    assert anon.get("/v1/board").status_code == 200
    assert anon.post("/auth/logout",headers={"origin":ORIGIN}).status_code == 303
    assert anon.get("/v1/board").status_code == 401


def test_gateway_envelope(app,monkeypatch):
    monkeypatch.setattr(cloud,"runtime",lambda:app)
    event = dict(version="2.0",rawPath="/v1/board",rawQueryString="",routeKey="$default",
        headers={"host":"example.execute-api.ap-south-1.amazonaws.com"},
        requestContext={"http":{"method":"GET","path":"/v1/board","sourceIp":"127.0.0.1"}})
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        assert cloud.handler(event,None)["statusCode"] == 401
        response = cloud.handler({**event,"cookies":[COOKIE+"="+token(app)]},None)
        assert response["statusCode"] == 200
        assert len(json.loads(response["body"])["zones"]) == 10
        assert cloud.handler({"wintershield_probe":"write"},None)["available"] == 501
        assert cloud.handler({"wintershield_probe":"read"},None)["sequence"] == 2
    finally:
        loop.close()
        asyncio.set_event_loop(None)


def test_restart_retry_and_expired_receipt(app):
    a = browser(app)
    write = donation()
    original = a.post("/v1/stock/adjust",json=write)
    assert original.status_code == 200
    app.client.delete_item(TableName=TABLE,Key={"PK":{"S":"RUN#main#blanket"},"SK":{"S":"IDEM#"+write["request_id"]}})
    b = browser(cloud.Cloud(app.client,TABLE,app.auth))
    assert b.post("/v1/stock/adjust",json=write).json() == original.json()
    assert b.post("/v1/stock/adjust",json=donation()).status_code == 409
    assert sum(s["available"] for s in b.get("/v1/stock").json()) == 511
    assert b.get("/v1/reconcile").json() == {"ok":True,"sequence":2,"problems":[]}
    assert sum(s["available"] for s in b.get("/v1/stock",headers={"X-WS-Item":"jacket"}).json()) == 180


def test_same_origin_and_no_demo_reset(app):
    a = browser(app)
    assert a.post("/v1/stock/adjust",headers={"origin":"https://elsewhere.example"},json=donation()).status_code==403
    for header in ["x-demo-item","x-demo-run","x-demo-weather"]:
        assert a.get("/v1/board",headers={header:"initial"}).status_code == 400
    assert a.get("/v1/stock",headers={"X-WS-Item":"food"}).status_code == 422
    assert a.get("/v1/stock").status_code == 200
    assert browser(app,"V01").get("/v1/ledger",headers={"Authorization":"Bearer "+token(app)}).status_code == 403
    assert browser(app,"V03").post("/v1/stock/adjust",json=donation()).status_code == 403
    assert a.get("/openapi.json").json()["paths"]["/v1/forecast"]["post"]["x-roles"] == ["coordinator"]


def test_aws_build_has_no_dev_token(app):
    for user in ["coordinator","V01","V15"]:
        web = browser(app,user)
        data = web.get("/")
        assert "wintershield-dev" not in data.text and "ws-actor" in data.text
        assert token(app,user) not in data.text and "no-store" in data.headers["cache-control"]
        assert web.get("/v1/tasks").status_code == 200
    assert web.get("/demo").status_code == 200
    assert web.get("/winter-lake.webp").headers["content-type"] == "image/webp"


def test_cloud_forecast_keeps_inventory(app,monkeypatch):
    monkeypatch.setattr("backend.wintershield.durable.fetch",lambda *_:dict(
        error="Fetch failed",source="Open-Meteo",zones={},fetched_at=None))
    a = browser(app)
    a.post("/v1/stock/adjust",json=donation()).raise_for_status()
    change = command(1,source="open")
    original = a.post("/v1/forecast",json=change)
    assert original.status_code == 200
    assert a.post("/v1/forecast",json=change).json()==original.json()
    assert a.post("/v1/forecast",json=command(1,source="replay")).status_code == 409
    assert browser(app,"V02").post("/v1/forecast",json=command(2,source="replay")).status_code == 403
    b = browser(cloud.Cloud(app.client,TABLE,app.auth))
    board = b.get("/v1/board").json()
    assert all(z["status"]=="held" and z["priority"] is None for z in board["zones"])
    assert b.post("/v1/forecast",json=command(2,source="replay")).status_code==200
    assert sum(s["available"] for s in b.get("/v1/stock").json())==511
    assert b.get("/v1/reconcile").json()["ok"]


def test_aws_approval_claim_and_pickup(app):
    c = browser(app)
    preview = c.post("/v1/plans/preview",json=command(1,item="blanket",purpose="initial"))
    assert preview.status_code == 200, preview.text[:300]
    plan = preview.json()["draft"]
    approved = c.post("/v1/plans/approve",json=command(plan["version"],plan_id=plan["plan_id"],snapshot_version=plan["snapshot_version"]))
    approved.raise_for_status()
    t = next(row for row in approved.json()["tasks"] if row["origin_id"]=="O1" and row["quantity"]<=50)
    v,w = browser(app,"V04"),browser(app,"V01")
    assert v.post("/v1/tasks/claim",json=command(1,task_id=t["task_id"])).status_code==200
    assert w.post("/v1/tasks/claim",json=command(1,task_id=t["task_id"])).status_code==409
    assert w.post("/v1/tasks/pickup",json=command(2,task_id=t["task_id"])).status_code==403
    assert v.post("/v1/tasks/pickup",json=command(2,task_id=t["task_id"])).status_code==200
    fresh = DurableService(app.client,TABLE,"blanket")
    assert fresh.reconcile(COORD)["ok"]
    assert sum(r["in_transit"] for r in fresh.read(COORD,"stock")) == t["quantity"]


def test_replay_after_later_report_cannot_break_the_board(app,monkeypatch):
    forecast = {"source":"Open-Meteo","zones":{},"fetched_at":"2026-12-21T12:00:00+00:00",
                "forecast_start":"2026-12-21T12:00:00+00:00"}
    monkeypatch.setattr("backend.wintershield.durable.fetch",lambda *_:forecast)
    c = browser(app)
    c.post("/v1/forecast",json=command(1,source="open")).raise_for_status()
    demand = c.get("/v1/requests").json()[0]
    c.post("/v1/requests/revise",json=command(1,requested=30,item="blanket",
          shelter_id=demand["shelter_id"],zone_id=demand["zone_id"],reported_at=forecast["fetched_at"])).raise_for_status()
    c.post("/v1/forecast",json=command(2,source="replay")).raise_for_status()
    board = c.get("/v1/board")
    board.raise_for_status()
    assert all(z["status"]=="held" for z in board.json()["zones"])
    assert c.get("/v1/reconcile").json()["ok"]
