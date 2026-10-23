from pathlib import Path

import matplotlib.pyplot as plt


def plot_throughput_comparison(results: dict, output_path: str):
    names = list(results.keys())
    values = [results[n]["throughput_mbps"] for n in names]
    plt.figure(figsize=(10, 6))
    bars = plt.bar(names, values, color=["#2ecc71", "#3498db", "#e74c3c", "#9b59b6", "#f39c12"])
    plt.xlabel("Storage / Workload")
    plt.ylabel("Throughput (MB/s)")
    plt.title("Throughput Comparison")
    plt.xticks(rotation=30, ha="right")
    for bar, val in zip(bars, values):
        plt.text(
            bar.get_x() + bar.get_width() / 2,
            bar.get_height(),
            f"{val:.1f}",
            ha="center",
            va="bottom",
            fontsize=8,
        )
    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150)
    plt.close()


def plot_latency_percentiles(results: dict, output_path: str):
    names = list(results.keys())
    avg = [results[n]["latency_avg_ms"] for n in names]
    p95 = [results[n]["latency_p95_ms"] for n in names]
    p99 = [results[n]["latency_p99_ms"] for n in names]
    x = range(len(names))
    width = 0.25
    plt.figure(figsize=(11, 6))
    plt.bar([i - width for i in x], avg, width=width, label="avg")
    plt.bar(list(x), p95, width=width, label="p95")
    plt.bar([i + width for i in x], p99, width=width, label="p99")
    plt.xticks(list(x), names, rotation=30, ha="right")
    plt.ylabel("Latency (ms)")
    plt.title("Latency Percentiles")
    plt.legend()
    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=150)
    plt.close()
