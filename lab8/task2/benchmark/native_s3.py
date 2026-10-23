import os
from io import BytesIO

import boto3
from botocore.client import Config

from .base import BenchmarkBase


class NativeS3SequentialWrite(BenchmarkBase):
    def __init__(self, endpoint, access_key, secret_key, bucket, size=1024 * 1024):
        super().__init__("native-s3-seq-write")
        self.endpoint = endpoint
        self.access_key = access_key
        self.secret_key = secret_key
        self.bucket = bucket
        self.size = size
        self.index = 0
        self.payload = os.urandom(size)
        self.client = None

    def setup(self):
        self.client = boto3.client(
            "s3",
            endpoint_url=self.endpoint,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            config=Config(signature_version="s3v4"),
            region_name="us-east-1",
        )
        try:
            self.client.create_bucket(Bucket=self.bucket)
        except Exception:
            pass
        self.index = 0

    def run_iteration(self) -> float:
        key = f"seq_w_{self.index}.bin"
        self.client.put_object(Bucket=self.bucket, Key=key, Body=self.payload)
        self.index += 1
        return float(self.size)

    def cleanup(self):
        for i in range(self.index):
            try:
                self.client.delete_object(Bucket=self.bucket, Key=f"seq_w_{i}.bin")
            except Exception:
                pass


class NativeS3SequentialRead(BenchmarkBase):
    def __init__(self, endpoint, access_key, secret_key, bucket, size=1024 * 1024, files=20):
        super().__init__("native-s3-seq-read")
        self.endpoint = endpoint
        self.access_key = access_key
        self.secret_key = secret_key
        self.bucket = bucket
        self.size = size
        self.files = files
        self.index = 0
        self.payload = os.urandom(size)
        self.client = None

    def setup(self):
        self.client = boto3.client(
            "s3",
            endpoint_url=self.endpoint,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            config=Config(signature_version="s3v4"),
            region_name="us-east-1",
        )
        try:
            self.client.create_bucket(Bucket=self.bucket)
        except Exception:
            pass
        for i in range(self.files):
            self.client.put_object(
                Bucket=self.bucket, Key=f"seq_r_{i}.bin", Body=self.payload
            )
        self.index = 0

    def run_iteration(self) -> float:
        key = f"seq_r_{self.index % self.files}.bin"
        obj = self.client.get_object(Bucket=self.bucket, Key=key)
        data = obj["Body"].read()
        self.index += 1
        return float(len(data))

    def cleanup(self):
        for i in range(self.files):
            try:
                self.client.delete_object(Bucket=self.bucket, Key=f"seq_r_{i}.bin")
            except Exception:
                pass


class NativeS3SmallFiles(BenchmarkBase):
    def __init__(self, endpoint, access_key, secret_key, bucket, size=4096):
        super().__init__("native-s3-small-files")
        self.endpoint = endpoint
        self.access_key = access_key
        self.secret_key = secret_key
        self.bucket = bucket
        self.size = size
        self.index = 0
        self.payload = os.urandom(size)
        self.client = None

    def setup(self):
        self.client = boto3.client(
            "s3",
            endpoint_url=self.endpoint,
            aws_access_key_id=self.access_key,
            aws_secret_access_key=self.secret_key,
            config=Config(signature_version="s3v4"),
            region_name="us-east-1",
        )
        try:
            self.client.create_bucket(Bucket=self.bucket)
        except Exception:
            pass
        self.index = 0

    def run_iteration(self) -> float:
        key = f"small_{self.index}.bin"
        self.client.put_object(Bucket=self.bucket, Key=key, Body=self.payload)
        obj = self.client.get_object(Bucket=self.bucket, Key=key)
        data = obj["Body"].read()
        self.client.delete_object(Bucket=self.bucket, Key=key)
        self.index += 1
        return float(len(data))

    def cleanup(self):
        pass
