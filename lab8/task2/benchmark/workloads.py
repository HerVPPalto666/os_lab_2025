import os
import random
from time import perf_counter_ns

from .metrics import calculate_results

MIB = 1024 * 1024
BLOCK = 4096
ITERATIONS = {"seq-write": 100, "seq-read": 100, "random-read": 100, "small-files": 1000}


def run_suite(storage):
    payload = os.urandom(MIB)
    small = payload[:BLOCK]
    generator = random.Random(33)
    names = [f"seq-{i}" for i in range(ITERATIONS["seq-write"])]
    results = {}
    for kind, count in ITERATIONS.items():
        durations = []
        total_bytes = 0
        for i in range(count):
            name = names[i % len(names)]
            offset = generator.randrange(MIB // BLOCK) * BLOCK if kind == "random-read" else 0
            start = perf_counter_ns()
            if kind == "seq-write":
                storage.write(name, payload)
                transferred = MIB
            elif kind == "small-files":
                key = f"small-{i}"
                storage.write(key, small)
                data = storage.read(key)
                storage.delete(key)
                transferred = 2 * BLOCK
            else:
                size = BLOCK if kind == "random-read" else MIB
                data = storage.read(name, offset, size if kind == "random-read" else None)
                transferred = len(data)
            durations.append((perf_counter_ns() - start) / 1e6)
            if kind != "seq-write":
                expected = small if kind == "small-files" else payload[offset:offset + size]
                if data != expected:
                    raise IOError(f"Данные после чтения отличаются: {kind}, итерация {i}")
            total_bytes += transferred
        stats = calculate_results(kind, total_bytes, durations, 0).to_dict()
        stats.update(iterations=count, bytes=total_bytes, samples_ms=durations)
        results[kind] = stats
    for name in names:
        storage.delete(name)
    return results
