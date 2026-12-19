"""Inspect the intended DynamoDB wire requests. This double is not an AWS emulator."""
from copy import deepcopy
from backend.wintershield.dynamo import DynamoRepository
from backend.wintershield.service import Service
from scripts.seed_demo import COORD,command


class Client:
    class exceptions:
        class TransactionCanceledException(Exception):
            response={"CancellationReasons":[{"Code":"ConditionalCheckFailed"}]}

        class TransactionConflictException(Exception):
            pass

    def __init__(self):
        self.rows={}
        self.batches=[]
        self.fail_once=True

    def get_item(self,Key,ConsistentRead,**kw):
        assert ConsistentRead
        found=self.rows.get(Key["SK"]["S"])
        return {"Item":deepcopy(found)} if found else {}

    def query(self,ExpressionAttributeValues,ConsistentRead,**kw):
        assert ConsistentRead
        prefix=ExpressionAttributeValues[":p"]["S"]
        return {"Items":[deepcopy(v) for k,v in self.rows.items() if k.startswith(prefix)]}

    def transact_write_items(self,TransactItems):
        if self.fail_once:
            self.fail_once=False
            raise self.exceptions.TransactionCanceledException()
        pending={}
        for action in TransactItems:
            p=action["Put"]
            item=p["Item"]
            sk=item["SK"]["S"]
            assert sk not in pending
            if sk in self.rows:
                assert p["ConditionExpression"]=="#v = :v"
                assert self.rows[sk]["version"]==p["ExpressionAttributeValues"][":v"]
            else:
                assert p["ConditionExpression"]=="attribute_not_exists(PK)"
            pending[sk]=deepcopy(item)
        self.batches.append(pending)
        self.rows.update(pending)


def test_adapter_conditions_and_receipt_after_expiry():
    client=Client()
    service=Service(DynamoRepository(client,"testtable","test-run"))
    data=command(origin_id="O1",item="blanket",quantity=10,direction="add")
    original=service.execute(COORD,"stock/adjust",data)
    assert len(client.batches)==1
    key="IDEM#"+data["request_id"]
    assert client.rows[key]["expires_at"]["N"].isdigit()
    del client.rows[key]
    assert service.execute(COORD,"stock/adjust",data)==original
    service.execute(COORD,"stock/adjust",command(1,origin_id="O1",item="blanket",quantity=2,direction="remove"))
    assert len(client.batches)==2
    assert service.read(COORD,"stock")[0]["available"]==8
    assert service.reconcile(COORD)["ok"]
