from contextlib import closing

from .base import Storage


class NativeS3(Storage):
    def __init__(self, client, bucket, prefix):
        self.client = client
        self.bucket = bucket
        self.prefix = prefix

    def write(self, name, data):
        self.client.put_object(Bucket=self.bucket, Key=self.prefix + name, Body=data)

    def read(self, name, offset=0, size=None):
        request = {"Bucket": self.bucket, "Key": self.prefix + name}
        if size is not None:
            request["Range"] = f"bytes={offset}-{offset + size - 1}"
        response = self.client.get_object(**request)
        with closing(response["Body"]) as body:
            return body.read()

    def delete(self, name):
        self.client.delete_object(Bucket=self.bucket, Key=self.prefix + name)
