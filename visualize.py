"""
Visualization module — generates charts from benchmark results.

Charts produced:
  1. Write total time comparison (bar chart)
  2. Read total time comparison (grouped bar chart)
  3. Average latency comparison (grouped bar chart)
  4. Cache effect — sequential reads (cold vs warm with speedup)
  5. Cache effect — random reads (cold vs warm with speedup)
  6. Resource metrics table (CPU, syscalls, block I/O)
"""

import os
import json
import matplotlib.pyplot as plt
import matplotlib
import numpy as np

matplotlib.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 11,
    "axes.titlesize": 14,
    "axes.labelsize": 12,
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "figure.facecolor": "white",
})

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "results")

COLORS = {
    "single": "#2196F3",
    "chunked": "#4CAF50",
    "individual": "#FF5722",
}
STRATEGY_LABELS = {
    "single": "Single File",
    "chunked": "Chunked",
    "individual": "Individual Files",
}


def _load_json(filename):
    path = os.path.join(RESULTS_DIR, filename)
    with open(path, "r") as f:
        return json.load(f)


def _save_fig(fig, filename):
    path = os.path.join(RESULTS_DIR, filename)
    fig.savefig(path)
    print(f"  Saved: {path}")
    plt.close(fig)


def _add_bar_labels(ax, bars, fmt="{:.2f}s"):
    """Add value labels on top of bars."""
    for bar in bars:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h,
                fmt.format(h), ha="center", va="bottom",
                fontsize=8, fontweight="bold")


# ─── Chart 1: Write Total Time ───────────────────────────────────────────

def plot_write_total_time():
    """Bar chart: total write time for all strategies."""
    data = _load_json("write_results.json")
    summaries = data["summaries"]
    strategies = list(summaries.keys())

    fig, ax = plt.subplots(figsize=(8, 5))

    names = [STRATEGY_LABELS.get(s, s) for s in strategies]
    times = [summaries[s]["write"]["time_mean"] for s in strategies]
    stds = [summaries[s]["write"]["time_std"] for s in strategies]
    colors = [COLORS.get(s, "#999") for s in strategies]

    bars = ax.bar(names, times, yerr=stds, capsize=5, color=colors,
                  edgecolor="white", linewidth=1.5, zorder=3)
    _add_bar_labels(ax, bars)

    ax.set_ylabel("Time (seconds)")
    ax.set_title("Write Performance — 100K Records")
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    _save_fig(fig, "write_total_time.png")


# ─── Chart 2: Read Total Time ────────────────────────────────────────────

def plot_read_total_time():
    """Grouped bar chart: read time for all strategies across all read modes."""
    data = _load_json("read_results.json")
    summaries = data["summaries"]
    strategies = list(summaries.keys())

    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(len(strategies))
    width = 0.2

    phases = [
        ("read_sequential_cold", "Seq Cold", "#1565C0"),
        ("read_sequential_warm", "Seq Warm", "#64B5F6"),
        ("read_random_cold", "Rand Cold", "#C62828"),
        ("read_random_warm", "Rand Warm", "#EF9A9A"),
    ]

    for i, (key, label, color) in enumerate(phases):
        times = [summaries[s].get(key, {}).get("time_mean", 0) for s in strategies]
        stds = [summaries[s].get(key, {}).get("time_std", 0) for s in strategies]
        ax.bar(x + i * width, times, width, label=label,
               yerr=stds, capsize=3, color=color, edgecolor="white",
               linewidth=0.8, zorder=3)

    ax.set_xlabel("Storage Strategy")
    ax.set_ylabel("Time (seconds)")
    ax.set_title("Read Performance — All Modes")
    ax.set_xticks(x + 1.5 * width)
    ax.set_xticklabels([STRATEGY_LABELS.get(s, s) for s in strategies])
    ax.legend(fontsize=9)
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    _save_fig(fig, "read_total_time.png")


# ─── Chart 3: Average Latency ────────────────────────────────────────────

def plot_avg_latency():
    """Grouped bar chart: average latency (ms/record) for write, seq read, rand read."""
    write_data = _load_json("write_results.json")
    read_data = _load_json("read_results.json")
    strategies = list(write_data["summaries"].keys())

    fig, ax = plt.subplots(figsize=(10, 6))
    x = np.arange(len(strategies))
    width = 0.15

    phases = [
        ("write", write_data, "Write", "#FF9800"),
        ("read_sequential_cold", read_data, "Seq Cold", "#1565C0"),
        ("read_sequential_warm", read_data, "Seq Warm", "#64B5F6"),
        ("read_random_cold", read_data, "Rand Cold", "#C62828"),
        ("read_random_warm", read_data, "Rand Warm", "#EF9A9A"),
    ]

    for i, (key, source, label, color) in enumerate(phases):
        latencies = [source["summaries"][s].get(key, {}).get("latency_mean", 0) for s in strategies]
        stds = [source["summaries"][s].get(key, {}).get("latency_std", 0) for s in strategies]
        ax.bar(x + i * width, latencies, width, label=label,
               yerr=stds, capsize=3, color=color, edgecolor="white",
               linewidth=0.8, zorder=3)

    ax.set_xlabel("Storage Strategy")
    ax.set_ylabel("Avg Latency (ms/record)")
    ax.set_title("Average Latency per Record — All Phases")
    ax.set_xticks(x + 2 * width)
    ax.set_xticklabels([STRATEGY_LABELS.get(s, s) for s in strategies])
    ax.legend(fontsize=9)
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    _save_fig(fig, "avg_latency.png")


# ─── Chart 4: Cache Effect — Sequential ──────────────────────────────────

def plot_cache_effect_sequential():
    """Cold vs warm cache for sequential reads with speedup annotations."""
    data = _load_json("read_results.json")
    summaries = data["summaries"]
    strategies = list(summaries.keys())

    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(strategies))
    width = 0.35
    labels = [STRATEGY_LABELS.get(s, s) for s in strategies]

    cold = [summaries[s].get("read_sequential_cold", {}).get("time_mean", 0) for s in strategies]
    warm = [summaries[s].get("read_sequential_warm", {}).get("time_mean", 0) for s in strategies]

    ax.bar(x - width / 2, cold, width, label="Cold Cache", color="#1565C0", edgecolor="white", zorder=3)
    ax.bar(x + width / 2, warm, width, label="Warm Cache", color="#64B5F6", edgecolor="white", zorder=3)

    # Speedup annotations
    for i in range(len(strategies)):
        if warm[i] > 0 and cold[i] > 0:
            speedup = cold[i] / warm[i]
            ax.annotate(f"{speedup:.1f}×", xy=(x[i], max(cold[i], warm[i])),
                        xytext=(0, 10), textcoords="offset points",
                        ha="center", fontsize=10, fontweight="bold", color="#333")

    ax.set_ylabel("Time (seconds)")
    ax.set_title("Cache Effect — Sequential Reads (100K records)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.legend()
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    _save_fig(fig, "cache_effect_sequential.png")


# ─── Chart 5: Cache Effect — Random ──────────────────────────────────────

def plot_cache_effect_random():
    """Cold vs warm cache for random reads with speedup annotations."""
    data = _load_json("read_results.json")
    summaries = data["summaries"]
    strategies = list(summaries.keys())

    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(strategies))
    width = 0.35
    labels = [STRATEGY_LABELS.get(s, s) for s in strategies]

    cold = [summaries[s].get("read_random_cold", {}).get("time_mean", 0) for s in strategies]
    warm = [summaries[s].get("read_random_warm", {}).get("time_mean", 0) for s in strategies]

    ax.bar(x - width / 2, cold, width, label="Cold Cache", color="#C62828", edgecolor="white", zorder=3)
    ax.bar(x + width / 2, warm, width, label="Warm Cache", color="#EF9A9A", edgecolor="white", zorder=3)

    for i in range(len(strategies)):
        if warm[i] > 0 and cold[i] > 0:
            speedup = cold[i] / warm[i]
            ax.annotate(f"{speedup:.1f}×", xy=(x[i], max(cold[i], warm[i])),
                        xytext=(0, 10), textcoords="offset points",
                        ha="center", fontsize=10, fontweight="bold", color="#333")

    ax.set_ylabel("Time (seconds)")
    ax.set_title("Cache Effect — Random Reads (1000 records)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.legend()
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    _save_fig(fig, "cache_effect_random.png")


# ─── Chart 6: Concurrent vs Single-Threaded ──────────────────────────────

def plot_concurrent_vs_single():
    """Bar chart: single-threaded random read vs concurrent read."""
    data = _load_json("read_results.json")
    summaries = data["summaries"]
    strategies = list(summaries.keys())

    fig, ax = plt.subplots(figsize=(8, 5))
    x = np.arange(len(strategies))
    width = 0.35
    labels = [STRATEGY_LABELS.get(s, s) for s in strategies]

    single = [summaries[s].get("read_random_cold", {}).get("time_mean", 0) for s in strategies]
    concurrent = [summaries[s].get("read_concurrent", {}).get("time_mean", 0) for s in strategies]

    ax.bar(x - width / 2, single, width, label="Single Thread", color="#FF9800", edgecolor="white", zorder=3)
    ax.bar(x + width / 2, concurrent, width, label="4 Workers", color="#4CAF50", edgecolor="white", zorder=3)

    # Speedup annotations
    for i in range(len(strategies)):
        if concurrent[i] > 0 and single[i] > 0:
            speedup = single[i] / concurrent[i]
            ax.annotate(f"{speedup:.1f}×", xy=(x[i], max(single[i], concurrent[i])),
                        xytext=(0, 10), textcoords="offset points",
                        ha="center", fontsize=10, fontweight="bold", color="#333")

    ax.set_ylabel("Time (seconds)")
    ax.set_title("Concurrent vs Single-Threaded — Random Read (1000 records)")
    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.legend()
    ax.grid(axis="y", alpha=0.3, zorder=0)
    ax.set_axisbelow(True)
    plt.tight_layout()
    _save_fig(fig, "concurrent_vs_single.png")

# ─── Table: Resource Metrics ─────────────────────────────────────────────

def plot_metrics_table():
    """Render resource metrics as a table image (CPU, syscalls, block I/O per phase)."""
    write_data = _load_json("write_results.json")
    read_data = _load_json("read_results.json")
    strategies = list(write_data["summaries"].keys())
    n_iter = write_data["config"]["num_iterations"]

    headers = ["Strategy", "Phase", "CPU Util (%)", "IOPS"]
    rows = []

    phase_map = [
        ("write", write_data, "Write"),
        ("read_sequential_cold", read_data, "Seq Cold"),
        ("read_sequential_warm", read_data, "Seq Warm"),
        ("read_random_cold", read_data, "Rand Cold"),
        ("read_random_warm", read_data, "Rand Warm"),
        ("read_concurrent", read_data, "Concurrent"),
    ]

    for s in strategies:
        label = STRATEGY_LABELS.get(s, s)
        for key, source, phase_label in phase_map:
            phase_data = source["summaries"][s].get(key, {})
            ru = phase_data.get("resource_usage", {})
            wall_time = phase_data.get("time_mean", 0)
            cpu_time = ru.get("cpu_time_total", 0)
            cpu_pct = (cpu_time / wall_time * 100) if wall_time > 0 else 0
            disk_xfrs = ru.get("disk_xfrs", 0)
            iops = disk_xfrs / wall_time if wall_time > 0 else 0

            rows.append([
                label,
                phase_label,
                f"{cpu_pct:.1f}",
                f"{iops:.0f}",
            ])

    fig, ax = plt.subplots(figsize=(14, max(3, 0.5 + 0.4 * len(rows))))
    ax.axis("off")

    table = ax.table(cellText=rows, colLabels=headers, loc="center", cellLoc="center")
    table.auto_set_font_size(False)
    table.set_fontsize(9)
    table.scale(1, 1.4)

    # Style header
    for j in range(len(headers)):
        table[0, j].set_facecolor("#37474F")
        table[0, j].set_text_props(color="white", fontweight="bold")

    # Alternate row colors, grouped by strategy
    for i in range(len(rows)):
        group = i // len(phase_map)
        color = "#E3F2FD" if group % 2 == 0 else "#FFF3E0"
        for j in range(len(headers)):
            table[i + 1, j].set_facecolor(color)

    ax.set_title(f"Resource Metrics (last iteration of {n_iter})",
                 fontsize=13, fontweight="bold", pad=20)
    plt.tight_layout()
    _save_fig(fig, "metrics_table.png")


# ─── Entry Point ─────────────────────────────────────────────────────────

def generate_all_charts():
    """Generate all charts from write_results.json and read_results.json."""
    print("\nGenerating charts...")
    plot_write_total_time()
    plot_read_total_time()
    plot_avg_latency()
    plot_cache_effect_sequential()
    plot_cache_effect_random()
    plot_concurrent_vs_single()
    plot_metrics_table()
    print("✓ All charts generated!")


if __name__ == "__main__":
    generate_all_charts()
