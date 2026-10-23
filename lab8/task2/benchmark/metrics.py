import math
from dataclasses import dataclass, asdict
from typing import List


@dataclass
class BenchmarkResult:
    name: str
    throughput_mbps: float
    iops: float
    latency_avg_ms: float
    latency_p95_ms: float
    latency_p99_ms: float
    errors: int

    def to_dict(self):
        return asdict(self)


def percentile(values: List[float], p: float) -> float:
    if not values:
        return 0.0
    data = sorted(values)
    k = (len(data) - 1) * (p / 100.0)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return data[int(k)]
    return data[f] * (c - k) + data[c] * (k - f)


def calculate_results(name, total_bytes, latencies, errors) -> BenchmarkResult:
    total_time_s = sum(latencies) / 1000.0 if latencies else 0.0
    throughput = (total_bytes / (1024 * 1024) / total_time_s) if total_time_s > 0 else 0.0
    iops = (len(latencies) / total_time_s) if total_time_s > 0 else 0.0
    avg = sum(latencies) / len(latencies) if latencies else 0.0
    return BenchmarkResult(
        name=name,
        throughput_mbps=throughput,
        iops=iops,
        latency_avg_ms=avg,
        latency_p95_ms=percentile(latencies, 95),
        latency_p99_ms=percentile(latencies, 99),
        errors=errors,
    )
