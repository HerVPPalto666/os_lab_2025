import matplotlib.pyplot as plt


def plot(results, out):
    for filename, fields, ylabel in [
        ("throughput", ["throughput_mbps"], "MiB/s"),
        ("latency", ["latency_avg_ms", "latency_p95_ms", "latency_p99_ms"], "мс"),
    ]:
        fig, axes = plt.subplots(2, 2, figsize=(11, 7), layout="constrained")
        labels = list(results)
        for ax, workload in zip(axes.flat, next(iter(results.values()))):
            width = 0.75 / len(fields)
            for index, field in enumerate(fields):
                positions = [i + (index - (len(fields) - 1) / 2) * width for i in range(len(labels))]
                ax.bar(positions, [results[label][workload][field] for label in labels],
                       width, label=field.removeprefix("latency_").removesuffix("_ms"))
            ax.set(xticks=range(len(labels)), xticklabels=labels, title=workload, ylabel=ylabel, yscale="log")
            if len(fields) > 1:
                ax.legend()
        fig.savefig(out / f"{filename}.png", dpi=150)
        plt.close(fig)
