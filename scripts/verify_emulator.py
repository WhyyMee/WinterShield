"""Test fresh clients in one Moto process. No filesystem, cloud or restart test."""
from threading import Lock
from unittest.mock import patch
import boto3
from moto import mock_aws
from scripts import check_dynamo_local, check_dynamo_race

# Moto's in-memory dictionary cannot handle concurrent reads during deepcopy.
# Serialize only individual SDK requests. Both service instances run concurrently.
request_lock = Lock()


class LocalTable:
    def __init__(self):
        self.db = boto3.client('dynamodb', region_name='ap-south-1')
        self.exceptions = self.db.exceptions

    def __getattr__(self, name):
        method = getattr(self.db, name)

        def request(*args, **kwargs):
            with request_lock:
                return method(*args, **kwargs)

        return request


@mock_aws
def main():
    print("Local Moto simulation. Individual SDK calls are serialized.")
    with patch.object(check_dynamo_local, "client", LocalTable), patch.object(
        check_dynamo_race, "client", LocalTable
    ):
        check_dynamo_local.check('write')
        check_dynamo_local.check('read')
        check_dynamo_race.check()


if __name__ == '__main__':
    main()
