#!/bin/bash
set -e

echo "${AWS_ACCESS_KEY_ID}:${AWS_SECRET_ACCESS_KEY}" > /etc/passwd-s3fs
chmod 600 /etc/passwd-s3fs

until curl -sf "${S3_ENDPOINT}/minio/health/live"; do
  echo "Waiting for MinIO..."
  sleep 2
done

mc alias set local "${S3_ENDPOINT}" "${AWS_ACCESS_KEY_ID}" "${AWS_SECRET_ACCESS_KEY}" || true
mc mb -p "local/${S3_BUCKET}" || true

mkdir -p /mnt/s3
s3fs "${S3_BUCKET}" /mnt/s3 \
  -o passwd_file=/etc/passwd-s3fs \
  -o url="${S3_ENDPOINT}" \
  -o use_path_request_style \
  -o allow_other \
  -o nonempty \
  -o parallel_count=15 \
  -o multipart_size=52

tail -f /dev/null
