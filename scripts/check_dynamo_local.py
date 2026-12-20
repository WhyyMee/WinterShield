"""On-disk test only. Start DynamoDB Local on loopback:18463 and run write then read."""
import argparse
import json

import boto3

from backend.wintershield.probe import probe
from backend.wintershield.durable import DurableService
from scripts.seed_demo import COORD


def client():
    return boto3.client("dynamodb", region_name="ap-south-1",
                        endpoint_url="http://127.0.0.1:18463",
                        aws_access_key_id="localtest", aws_secret_access_key="localtest")


def check(phase):
    db, table = client(), "WinterShieldLocal"
    if phase == "write":
        try:
            db.create_table(TableName=table, BillingMode="PAY_PER_REQUEST",
                KeySchema=[{"AttributeName":"PK","KeyType":"HASH"},{"AttributeName":"SK","KeyType":"RANGE"}],
                AttributeDefinitions=[{"AttributeName":x,"AttributeType":"S"} for x in ("PK","SK")])
        except db.exceptions.ResourceInUseException:
            pass
    print(json.dumps(probe(db, table, phase)))
    for item in ["blanket", "jacket"]:
        svc = DurableService(db, table, item)
        if not svc.reconcile(COORD)["ok"]:
            raise RuntimeError("Unbalanced inventory")
        print(item, "stock", sum(row["net_donations"] for row in svc.read(COORD, "stock")))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("phase", choices=["write","read"])
    check(parser.parse_args().phase)
