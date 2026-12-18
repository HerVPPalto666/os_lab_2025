#!/bin/bash
set -euo pipefail
mount-s3.sh benchmark goofys
cd /lab/task2
exec python -m benchmark.main --s3-endpoint "$S3_ENDPOINT" --s3fs-mount /mnt/s3fs --goofys-mount /mnt/goofys --output /results
