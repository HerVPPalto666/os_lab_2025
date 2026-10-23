#!/usr/bin/env python3
import argparse
import json
import tempfile
from pathlib import Path

from benchmark.filesystem import (
    FilesystemRandomIO,
    FilesystemSequentialRead,
    FilesystemSequentialWrite,
    FilesystemSmallFiles,
)
from benchmark.native_s3 import (
    NativeS3SequentialRead,
    NativeS3SequentialWrite,
    NativeS3SmallFiles,
)
from benchmark import workloads
from benchmark.visualize import plot_latency_percentiles, plot_throughput_comparison


def run_fs_suite(root: Path, label: str, scale: float = 1.0):
    results = {}
    benches = [
        (
            FilesystemSequentialWrite(str(root / "seqw"), size=int(1024 * 1024 * scale)),
            max(5, int(workloads.SEQUENTIAL_WRITE["iterations"] * scale)),
        ),
        (
            FilesystemSequentialRead(
                str(root / "seqr"),
                size=int(1024 * 1024 * scale),
                files=max(5, int(workloads.SEQUENTIAL_READ["files"] * scale)),
            ),
            max(5, int(workloads.SEQUENTIAL_READ["iterations"] * scale)),
        ),
        (
            FilesystemRandomIO(str(root / "rand")),
            max(10, int(workloads.RANDOM_IO["iterations"] * scale)),
        ),
        (
            FilesystemSmallFiles(str(root / "small")),
            max(10, int(workloads.SMALL_FILES["iterations"] * scale)),
        ),
    ]
    for bench, iters in benches:
        result = bench.run(iterations=iters)
        results[f"{label}:{result.name.split(':', 1)[0]}"] = result.to_dict()
    return results


def run_native_suite(endpoint, access, secret, bucket, scale=1.0):
    results = {}
    benches = [
        (
            NativeS3SequentialWrite(endpoint, access, secret, bucket, size=int(256 * 1024 * scale)),
            max(5, int(15 * scale)),
        ),
        (
            NativeS3SequentialRead(
                endpoint, access, secret, bucket, size=int(256 * 1024 * scale), files=5
            ),
            max(5, int(15 * scale)),
        ),
        (
            NativeS3SmallFiles(endpoint, access, secret, bucket, size=4096),
            max(10, int(20 * scale)),
        ),
    ]
    for bench, iters in benches:
        result = bench.run(iterations=iters)
        results[result.name] = result.to_dict()
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="results")
    parser.add_argument("--s3-endpoint", default="http://127.0.0.1:9000")
    parser.add_argument("--access-key", default="minioadmin")
    parser.add_argument("--secret-key", default="minioadmin123")
    parser.add_argument("--bucket", default="benchmark")
    parser.add_argument("--skip-s3", action="store_true")
    parser.add_argument("--s3fs-mount", default="")
    parser.add_argument("--goofys-mount", default="")
    args = parser.parse_args()

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    all_results = {}

    with tempfile.TemporaryDirectory(prefix="bench_local_") as tmp:
        all_results.update(run_fs_suite(Path(tmp), "local-fs", scale=0.5))

    if args.s3fs_mount:
        all_results.update(run_fs_suite(Path(args.s3fs_mount), "s3fs", scale=0.3))
    if args.goofys_mount:
        all_results.update(run_fs_suite(Path(args.goofys_mount), "goofys", scale=0.3))

    if not args.skip_s3:
        try:
            all_results.update(
                run_native_suite(
                    args.s3_endpoint,
                    args.access_key,
                    args.secret_key,
                    args.bucket,
                    scale=0.5,
                )
            )
        except Exception as exc:
            print(f"Native S3 skipped: {exc}")

    raw_path = out / "raw_results.json"
    raw_path.write_text(json.dumps(all_results, indent=2))
    plot_throughput_comparison(all_results, str(out / "throughput.png"))
    plot_latency_percentiles(all_results, str(out / "latency.png"))
    print(f"Saved results to {raw_path}")


if __name__ == "__main__":
    main()
