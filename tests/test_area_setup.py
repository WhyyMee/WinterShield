"""No network calls. Check the commands and avoid exposing secrets or resetting users."""
from unittest.mock import Mock
import pytest
import setup_areas as setup


def test_setup_preserves_confirmed_and_creates_four(monkeypatch):
    users=setup.users
    monkeypatch.setattr(users,"target",lambda:("pool","https://example.org"))
    def inspect(pool,name):
        if name in setup.COORDINATORS[1:]:
            return None
        return "sub","CONFIRMED",["coordinator" if name=="coordinator" else "volunteer"],"date"
    monkeypatch.setattr(users,"inspect",inspect)
    runner=Mock()
    monkeypatch.setattr(users,"run",runner)
    names=setup.COORDINATORS+setup.VOLUNTEERS
    setup.accounts("pool",names,False)
    runner.assert_not_called()
    setup.accounts("pool",names,True)
    assert [call.args for call in runner.call_args_list]==[("create",n) for n in setup.COORDINATORS[1:]]
    assert len(setup.VOLUNTEERS)==10

def test_setup_stops_on_unfinished(monkeypatch):
    monkeypatch.setattr(setup.users,'inspect', lambda *_: ("sub","FORCE_CHANGE_PASSWORD",[],"date"))
    runner=Mock()
    monkeypatch.setattr(setup.users,"run",runner)
    with pytest.raises(RuntimeError,match="Inspect"):
        setup.accounts("pool",setup.COORDINATORS,True)
    runner.assert_not_called()

def test_brand_scopes_client(monkeypatch):
    ops=[]
    def fake(service,op,*args):
        ops.append(op)
        if op=="describe-stack-resource":
            return {"StackResourceDetail":{"ResourceType":"AWS::Cognito::UserPoolClient","PhysicalResourceId":"id"}}
        if op=="describe-user-pool-client":
            return {"UserPoolClient":{"ClientId":"id","UserPoolId":"pool"}}
        assert args[:4]==("--user-pool-id","pool","--client-id","id")
        if op=="set-ui-customization":
            assert args[-1].startswith('fileb://') and args[-1].endswith("wordmark.png")
            assert args[-3].endswith("cognito.css")
            return {}
        return {"UICustomization":{"ClientId":"id","ImageUrl":"test","CSS":"#ff8a5b"}}
    monkeypatch.setattr(setup.users,'aws',fake)
    monkeypatch.setattr('builtins.input',lambda _:"BRAND")
    setup.brand("pool")
    assert ops[-2:]==["set-ui-customization","get-ui-customization"]
