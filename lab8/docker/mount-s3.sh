#!/bin/bash
set -euo pipefail
bucket=${1:?bucket}
export AWS_DEFAULT_REGION=us-east-1
python - "$bucket" <<'PY'
import os, sys, time
import boto3
from botocore.exceptions import ClientError, EndpointConnectionError
s3 = boto3.client("s3", endpoint_url=os.environ["S3_ENDPOINT"])
for attempt in range(60):
    try:
        s3.list_buckets()
        break
    except EndpointConnectionError:
        if attempt == 59:
            raise
        time.sleep(1)
try:
    s3.create_bucket(Bucket=sys.argv[1])
except ClientError as error:
    if error.response["Error"]["Code"] != "BucketAlreadyOwnedByYou":
        raise
PY
mkdir -p /mnt/s3fs
s3fs "$bucket" /mnt/s3fs -o use_path_request_style -o "url=$S3_ENDPOINT"
mountpoint -q /mnt/s3fs
if [[ ${2:-} == goofys ]]; then
    mkdir -p /mnt/goofys
    goofys -o subtype=goofys --endpoint "$S3_ENDPOINT" --region us-east-1 "$bucket" /mnt/goofys
    mountpoint -q /mnt/goofys
fi
