"""Демонстрация через stdin CLI и независимую проверку объекта через S3 API."""
import os
import subprocess
import sys
import time
from pathlib import Path
from uuid import uuid4

import boto3
from botocore.exceptions import ClientError


def wait_for(check, description, timeout=30):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        if check():
            print(description, flush=True)
            return
        time.sleep(0.2)
    raise TimeoutError(description)


def main():
    key = f"demo-{uuid4().hex[:8]}.txt"
    data = "Привет, ПИН-33!"
    client = boto3.client("s3", endpoint_url=os.environ["S3_ENDPOINT"])
    bucket = "hybrid-storage"

    def in_bucket():
        try:
            obj = client.get_object(Bucket=bucket, Key=key)
        except ClientError as error:
            if error.response["Error"]["Code"] == "NoSuchKey":
                return False
            raise
        return obj["Body"].read() == data.encode()

    env = dict(os.environ, HOT_TO_WARM_SEC="3", WARM_TO_COLD_SEC="9")
    cli = subprocess.Popen([sys.executable, "-u", str(Path(__file__).with_name("hybrid_storage.py"))],
                           env=env, stdin=subprocess.PIPE, text=True)
    try:
        def command(line):
            print(line, file=cli.stdin, flush=True)

        command(f"put {key} {data}")
        wait_for(lambda: (Path(env["HOT_PATH"]) / key).exists(), "1. Файл появился в HOT")
        wait_for(in_bucket, "2. WARM: содержимое проверено прямым GET из бакета MinIO")
        wait_for(lambda: (Path(env["COLD_PATH"]) / key).exists() and not in_bucket(),
                 "3. Файл перешёл в COLD, ключ удалён из MinIO")
        command(f"get {key}")
        wait_for(lambda: (Path(env["HOT_PATH"]) / key).read_bytes() == data.encode()
                 if (Path(env["HOT_PATH"]) / key).exists() else False,
                 "4. После get исходные байты снова в HOT")
        command("metrics")
        command("quit")
        if cli.wait(timeout=5):
            raise RuntimeError("CLI завершился с ошибкой")
    finally:
        if cli.poll() is None:
            cli.terminate()
            cli.wait()


if __name__ == "__main__":
    main()
