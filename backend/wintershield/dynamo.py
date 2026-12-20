"""Low-level boto3 client adapter. Version-fenced reads and one conditional commit."""
import json
import random
import time
from .repository import Conflict, Transaction, receipt_for


class DynamoRepository:
    def __init__(self,client,table,run,ttl_seconds=86400):
        self.client,self.table,self.pk=client,table,"RUN#"+run
        self.ttl_seconds=ttl_seconds

    def _key(self,sk):
        return {"PK":{"S":self.pk},"SK":{"S":sk}}

    def _fetch(self,sk):
        item=self.client.get_item(TableName=self.table,Key=self._key(sk),ConsistentRead=True).get("Item")
        return json.loads(item["body"]["S"]) if item else None

    def get(self,key):
        return self._fetch("ROW#"+key)

    def receipt(self,request_id):
        cached=self._fetch("IDEM#"+request_id)
        if cached is not None:
            return cached
        # Permanent ledger prevents a delayed retry after the TTL cleanup.
        event=self._fetch("EVENT#"+request_id)
        return event["receipt"] if event else None

    def _query(self,prefix):
        params=dict(TableName=self.table,ConsistentRead=True,
            KeyConditionExpression="PK = :pk AND begins_with(SK, :p)",
            ExpressionAttributeValues={":pk":{"S":self.pk},":p":{"S":prefix}})
        result={}
        while True:
            page=self.client.query(**params)
            for entry in page["Items"]:
                result[entry["SK"]["S"][len(prefix):]]=json.loads(entry["body"]["S"])
            if "LastEvaluatedKey" not in page:
                return result
            params["ExclusiveStartKey"]=page["LastEvaluatedKey"]

    def _sequence(self):
        return (self._fetch("META") or {}).get("version",0)

    def _snapshot(self,audit):
        for _ in range(12):
            seq=self._sequence()
            rows=self._query("ROW#")
            events=self.ledger() if audit else []
            if seq==self._sequence():
                return seq,rows,events
        raise Conflict("Could not obtain a consistent snapshot")

    def snapshot(self):
        return self._snapshot(False)[:2]

    def audited_snapshot(self):
        return self._snapshot(True)

    def ledger(self):
        return sorted((v["event"] for v in self._query("EVENT#").values()),key=lambda e:e["sequence"])

    def _put(self,sk,body,prior=0,ttl=None):
        item={**self._key(sk),"body":{"S":json.dumps(body,separators=(",",":"),allow_nan=False)},
              "version":{"N":str(prior+1)}}
        if ttl is not None:
            item["expires_at"]={"N":str(ttl)}
        put={"TableName":self.table,"Item":item,"ConditionExpression":"attribute_not_exists(PK)"}
        if prior:
            put.update(ConditionExpression="#v = :v",ExpressionAttributeNames={"#v":"version"},
                       ExpressionAttributeValues={":v":{"N":str(prior)}})
        if len(json.dumps(item).encode())>400*1024:
            raise ValueError("Item too large")
        return {"Put":put}

    def prepare(self,request_id,tx,commit):
        """Prepare the same version-fenced writes for single or multi-item approvals."""
        seq=tx.sequence
        receipt=receipt_for(commit)
        actions=[self._put("META",{"version":seq+1},seq),
                 self._put("EVENT#"+request_id,{"event":commit.event,"receipt":receipt}),
                 self._put("IDEM#"+request_id,receipt,ttl=int(time.time())+self.ttl_seconds)]
        actions.extend(self._put("ROW#"+k,row,row["version"]-1) for k,row in tx.pending.items())
        return receipt,actions

    def transaction(self,request_id,operation):
        for attempt in range(12):
            previous=self.receipt(request_id)
            if previous is not None:
                return previous
            seq,rows=self.snapshot()
            # Another writer may have committed the same command during the read.
            previous=self.receipt(request_id)
            if previous is not None:
                return previous
            tx=Transaction(rows,seq)
            commit=operation(tx)
            receipt,actions=self.prepare(request_id,tx,commit)
            if len(actions)>100 or len(json.dumps(actions).encode())>4*1024*1024:
                raise ValueError("Transaction exceeds DynamoDB limits")
            try:
                self.client.transact_write_items(TransactItems=actions)
                return receipt
            except self.client.exceptions.TransactionCanceledException as exc:
                codes={c.get("Code") for c in exc.response.get("CancellationReasons",[])}
                if codes-{None,"None","ConditionalCheckFailed","TransactionConflict"}:
                    raise
            except self.client.exceptions.TransactionConflictException:
                pass
            time.sleep(random.uniform(0,min(.1,.002*2**attempt)))
        previous=self.receipt(request_id)
        if previous is not None:
            return previous
        raise Conflict("Retry budget exhausted")
