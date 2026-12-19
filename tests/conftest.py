"""Run the same domain and HTTP suite with --repository=dynamo and moto installed."""
import pytest
from uuid import uuid4
from backend.wintershield.repository import InMemoryRepository
from backend.wintershield.dynamo import DynamoRepository
from backend.wintershield.service import Service


def pytest_addoption(parser):
    parser.addoption("--repository",choices=["memory","dynamo"],default="memory")


@pytest.fixture(scope="session")
def repositories(request):
    if request.config.getoption("--repository")=="memory":
        yield InMemoryRepository
        return
    # Explicit selection fails loudly if moto or boto3 is missing.
    import boto3
    from moto import mock_aws
    with mock_aws():
        client=boto3.client("dynamodb",region_name="us-east-1",
             aws_access_key_id="testing",aws_secret_access_key="testing")
        client.create_table(TableName="WinterShield",BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName":"PK","KeyType":"HASH"},{"AttributeName":"SK","KeyType":"RANGE"}],
            AttributeDefinitions=[{"AttributeName":k,"AttributeType":"S"} for k in ("PK","SK")])
        client.update_time_to_live(TableName="WinterShield",
            TimeToLiveSpecification={"AttributeName":"expires_at","Enabled":True})
        yield lambda:DynamoRepository(client,"WinterShield",uuid4().hex)


@pytest.fixture
def svc(repositories):
    return Service(repositories())
