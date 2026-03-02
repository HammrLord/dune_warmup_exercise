import os
import time
import json
import resource
import platform
import subprocess
import statistics

from generate_data import (
    get_random_read_ids,
    NUM_RECORDS,
    RANDOM_READ_COUNT,
)
from cache_utils import purge_cache, get_system_info, clear_pycache


COOLDOWN_SECONDS = 2
NUM_ITERATIONS = 5
CONCURRENT_WORKERS = 4


def _collect_resource_usage():
    """Snapshot of process resource usage for before/after diffing."""
    ru = resource.getrusage(resource.RUSAGE_SELF)
    return {
        "user_cpu_time": ru.ru_utime,
        "system_cpu_time": ru.ru_stime,
        "voluntary_ctx_switches": ru.ru_nvcsw,
        "involuntary_ctx_switches": ru.ru_nivcsw,
        "block_input_ops": ru.ru_inblock,
        "block_output_ops": ru.ru_oublock,
    }


def _snapshot_iostat():
    """Grab cumulative disk stats from iostat. Returns {xfrs, mb} or zeros on failure."""
    try:
        if platform.system() == "Darwin":
            out = subprocess.run(
                ["iostat", "-I", "-d", "-c", "1"],
                capture_output=True, text=True, timeout=5,
            ).stdout
        else:
            # Linux: iostat not guaranteed, skip
            return {"xfrs": 0, "mb": 0.0}

        lines = [l.strip() for l in out.strip().splitlines() if l.strip()]
        # Last line has the values: KB/t  xfrs  MB
        values = lines[-1].split()
        return {"xfrs": int(values[1]), "mb": float(values[2])}
    except Exception:
        return {"xfrs": 0, "mb": 0.0}


def _diff_resource(before, after):
    """Delta between two resource snapshots."""
    return {k: after[k] - before[k] for k in before}


def _run_phase(phase_fn, *args):
    """Time a benchmark phase and collect resource usage."""
    # Snapshots BEFORE timing (don't pollute measurements)
    io_before = _snapshot_iostat()
    ru_before = _collect_resource_usage()

    start = time.perf_counter()
    result = phase_fn(*args)
    elapsed = time.perf_counter() - start

    # Snapshots AFTER timing
    ru_after = _collect_resource_usage()
    io_after = _snapshot_iostat()

    ru_diff = _diff_resource(ru_before, ru_after)

    records_count = result.get("records_read", NUM_RECORDS)
    result["total_time"] = elapsed
    result["avg_latency_ms"] = (elapsed / records_count) * 1000
    result["resource_usage"] = {
        "cpu_time_user": ru_diff["user_cpu_time"],
        "cpu_time_system": ru_diff["system_cpu_time"],
        "cpu_time_total": ru_diff["user_cpu_time"] + ru_diff["system_cpu_time"],
        "system_calls": ru_diff["voluntary_ctx_switches"] + ru_diff["involuntary_ctx_switches"],
        "block_reads": ru_diff["block_input_ops"],
        "block_writes": ru_diff["block_output_ops"],
        "disk_xfrs": io_after["xfrs"] - io_before["xfrs"],
        "disk_mb": round(io_after["mb"] - io_before["mb"], 2),
    }
    return result


def run_strategy_benchmark(strategy_class, flush_cache=True):
    """Run the complete benchmark for one storage strategy."""
    strategy = strategy_class()
    random_ids = get_random_read_ids()
    results = {
        "strategy": strategy.name,
        "write": [],
        "read_sequential_cold": [],
        "read_sequential_warm": [],
        "read_random_cold": [],
        "read_random_warm": [],
        "read_concurrent": [],
    }

    print(f"\n{'='*60}")
    print(f"  Strategy: {strategy.name}")
    print(f"{'='*60}")

    # Warmup run (discarded)
    print("  [warmup] Writing...")
    strategy.write_all()
    strategy.cleanup()
    time.sleep(COOLDOWN_SECONDS)

    # Measured iterations
    for i in range(1, NUM_ITERATIONS + 1):
        print(f"\n  --- Iteration {i}/{NUM_ITERATIONS} ---")
        strategy.cleanup()
        time.sleep(COOLDOWN_SECONDS)

        # Write
        print(f"    Writing {NUM_RECORDS:,} records...")
        w = _run_phase(strategy.write_all)
        results["write"].append(w)
        print(f"    → {w['total_time']:.3f}s, {w['avg_latency_ms']:.3f}ms/record")

        # Sequential read — cold
        if flush_cache:
            purge_cache()
            time.sleep(1)
        sc = _run_phase(strategy.read_sequential)
        results["read_sequential_cold"].append(sc)
        print(f"    → Seq cold: {sc['total_time']:.3f}s")

        # Sequential read — warm
        sw = _run_phase(strategy.read_sequential)
        results["read_sequential_warm"].append(sw)
        print(f"    → Seq warm: {sw['total_time']:.3f}s")

        # Random read — cold
        if flush_cache:
            purge_cache()
            time.sleep(1)
        rc = _run_phase(strategy.read_random, random_ids)
        results["read_random_cold"].append(rc)
        print(f"    → Rand cold: {rc['total_time']:.3f}s")

        # Random read — warm
        rw = _run_phase(strategy.read_random, random_ids)
        results["read_random_warm"].append(rw)
        print(f"    → Rand warm: {rw['total_time']:.3f}s")

        # Concurrent read (warm cache, N workers)
        cc = _run_phase(strategy.read_concurrent, random_ids, CONCURRENT_WORKERS)
        results["read_concurrent"].append(cc)
        print(f"    → Concurrent ({CONCURRENT_WORKERS} workers): {cc['total_time']:.3f}s")

        time.sleep(COOLDOWN_SECONDS)

    strategy.cleanup()
    return results


def compute_summary(results):
    """Compute mean ± std for each phase."""
    summary = {"strategy": results["strategy"]}

    for phase in ["write", "read_sequential_cold", "read_sequential_warm",
                   "read_random_cold", "read_random_warm", "read_concurrent"]:
        iterations = results[phase]
        if not iterations:
            continue

        times = [r["total_time"] for r in iterations]
        latencies = [r["avg_latency_ms"] for r in iterations]

        summary[phase] = {
            "time_mean": statistics.mean(times),
            "time_std": statistics.stdev(times) if len(times) > 1 else 0,
            "latency_mean": statistics.mean(latencies),
            "latency_std": statistics.stdev(latencies) if len(latencies) > 1 else 0,
            "resource_usage": iterations[-1]["resource_usage"],
        }

    return summary


def run_all_benchmarks(strategies=None, flush_cache=True):
    """Run benchmarks for all (or selected) strategies."""
    from storage_strategies import STRATEGIES

    if strategies is None:
        strategies = STRATEGIES

    clear_pycache()

    system_info = get_system_info()
    print(f"System: {system_info['os']} {system_info.get('os_version', '')}")
    print(f"CPU cores: {system_info['cpu_count']}")
    print(f"Filesystem: {system_info.get('filesystem', 'unknown')}")
    print(f"Python: {system_info['python_version']}")
    print(f"Cache flushing: {'enabled' if flush_cache else 'disabled'}")

    all_summaries = {}
    for name, cls in strategies.items():
        results = run_strategy_benchmark(cls, flush_cache=flush_cache)
        all_summaries[name] = compute_summary(results)

    config = {
        "num_records": NUM_RECORDS,
        "random_read_count": RANDOM_READ_COUNT,
        "num_iterations": NUM_ITERATIONS,
        "cooldown_seconds": COOLDOWN_SECONDS,
        "cache_flush_enabled": flush_cache,
    }

    # Split into write and read outputs
    write_summaries = {}
    read_summaries = {}
    for name, summary in all_summaries.items():
        write_summaries[name] = {
            "strategy": summary["strategy"],
            "write": summary["write"],
        }
        read_summaries[name] = {
            "strategy": summary["strategy"],
            "read_sequential_cold": summary.get("read_sequential_cold"),
            "read_sequential_warm": summary.get("read_sequential_warm"),
            "read_random_cold": summary.get("read_random_cold"),
            "read_random_warm": summary.get("read_random_warm"),
            "read_concurrent": summary.get("read_concurrent"),
        }

    results_dir = os.path.join(os.path.dirname(__file__), "results")
    os.makedirs(results_dir, exist_ok=True)

    write_path = os.path.join(results_dir, "write_results.json")
    with open(write_path, "w") as f:
        json.dump({"system_info": system_info, "config": config, "summaries": write_summaries}, f, indent=2, default=str)
    print(f"\n✓ Write results saved to {write_path}")

    read_path = os.path.join(results_dir, "read_results.json")
    with open(read_path, "w") as f:
        json.dump({"system_info": system_info, "config": config, "summaries": read_summaries}, f, indent=2, default=str)
    print(f"✓ Read results saved to {read_path}")

    return {"write": write_summaries, "read": read_summaries, "config": config, "system_info": system_info}
