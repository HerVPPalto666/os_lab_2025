import argparse
import json
import os
import platform
import subprocess
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import boto3

from .filesystem import Filesystem
from .native_s3 import NativeS3
from .visualize import plot
from .workloads import run_suite


def mount_type(path, driver):
    result = subprocess.check_output(
        ["findmnt", "--mountpoint", str(path), "--noheadings", "--output", "FSTYPE,SOURCE"],
        text=True,
    ).strip()
    if driver not in result.lower() or "fuse" not in result.lower():
        raise ValueError(f"{path}: ожидался {driver}, получено {result!r}")
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="results")
    parser.add_argument("--s3-endpoint", default="http://127.0.0.1:9000")
    parser.add_argument("--bucket", default="benchmark")
    parser.add_argument("--skip-s3", action="store_true", help="только локальная проверка")
    parser.add_argument("--s3fs-mount", type=Path)
    parser.add_argument("--goofys-mount", type=Path)
    args = parser.parse_args()
    roots = {"local-fs": None}
    mounts = {}
    if not args.skip_s3:
        for driver, path in [("s3fs", args.s3fs_mount), ("goofys", args.goofys_mount)]:
            if path is None:
                parser.error(f"укажите --{driver}-mount для полного сравнения")
            mounts[driver] = mount_type(path, driver)
            roots[driver] = path

    results = {}
    for label, root in roots.items():
        print(f"Измеряется {label}", flush=True)
        with tempfile.TemporaryDirectory(prefix="lab8-", dir=root) as directory:
            results[label] = run_suite(Filesystem(Path(directory)))
    if not args.skip_s3:
        print("Измеряется native-s3", flush=True)
        client = boto3.client("s3", endpoint_url=args.s3_endpoint, region_name="us-east-1")
        prefix = f"lab8-{uuid4()}/"
        try:
            results["native-s3"] = run_suite(NativeS3(client, args.bucket, prefix))
        finally:
            # При прерывании очищаем только уникальный префикс своего запуска.
            pages = client.get_paginator("list_objects_v2").paginate(Bucket=args.bucket, Prefix=prefix)
            for page in pages:
                for obj in page.get("Contents", []):
                    client.delete_object(Bucket=args.bucket, Key=obj["Key"])
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    metadata = dict(utc=datetime.now(timezone.utc).isoformat(), kernel=platform.release(),
                    python=platform.python_version(), machine=platform.machine(), mounts=mounts,
                    endpoint=None if args.skip_s3 else args.s3_endpoint,
                    mode="local" if args.skip_s3 else "full")
    (out / "raw_results.json").write_text(json.dumps(dict(environment=metadata, results=results), indent=2))
    plot(results, out)
    print(f"Результаты сохранены в {out}")


if __name__ == "__main__":
    main()
