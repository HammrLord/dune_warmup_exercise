# Fine-Grained Storage Simulation and I/O Performance Analysis Task: Reproduction Steps

This repository contains my implementation of the evaluation task for GSoC-26. I went a little ahead and added a few more metrics and strategies to make it more comprehensive. Mindset behind building it this way was to gain practical experience and replicate the core fine-grained storage challenges outlined in the [High Energy Physics Software Foundation (HSF) proposal](https://hepsoftwarefoundation.org/gsoc/2026/proposal_DUNE_FORM.html).

Kindly follow these steps to reproduce the exact metrics and charts discussed in the final report.

## 1. Reproduction Steps
**OS Compatibility:** This benchmarking suite uses the Unix-only `resource` module to track OS-level CPU context switches. It is fully supported on macOS and Linux, but will not run natively on standard Windows environments.

*Note: The script uses iostat to measure disk I/O. Kindly install it if not already installed. Otherwise it will give 0 values by default.*

Install the required plotting dependencies:
```bash
pip install -r requirements.txt
```
To reproduce the full suite of metrics (Write, Sequential Cold/Warm, Random Cold/Warm, and Concurrent) across all strategies, run:
```bash
python run.py
```
*Note: Because this script measures "Cold Cache" performance by dropping the OS Page Cache, it will prompt for your local `sudo` password on macOS.*

If you cannot grant `sudo` privileges or are running in an automated CI environment, use the non-cache-flushing flag:
```bash
python run.py --no-cache-flush
```


### 2. Review Generated Artifacts
Upon completion, the benchmark will output raw empirical data and fully rendered matplotlib charts.

1.  **Raw Data:** Open `results/write_results.json` and `results/read_results.json`. These contain the precise timing, CPU utilization, I/O transfer volume, and context switch data for every phase and iteration.
2.  **Visualizations:** Open the `results/` folder to view the generated PNGs.
    *   `metrics_table.png`: The exact table isolating Concurrent Random Read Physical IOPS (`disk_xfrs`/`time`), CPU utilization, and System Calls.
    *   `concurrent_vs_single.png`: Shows the exact speedup multiplier of the 4-thread `ThreadPoolExecutor` lock-free implementation.
    *   `read_total_time.png` & `write_total_time.png`: High-level duration comparisons mapping directly to the "Total Time" report metrics.

*(To clean up the 150MB of generated test data and all results, run `python run.py --clean`)*

## 3. Benchmark Metric Definitions
To ensure objective replication and transparency, the benchmark captures both application-level elapsed time and OS-level hardware counters:

*   **Total Time (sec):** Absolute wall-clock duration of the workload, measured via high-precision `time.perf_counter()` to bypass system clock drift.
*   **Avg Latency/Record (ms):** Mean time required to fetch a single sub-record, derived by dividing *Total Time* by the *Sub-Record Count*.
*   **System Calls:** The total number of voluntary and involuntary thread context switches executed by the OS kernel, capturing the overhead of VFS operations like `open()` and `close()` via `resource.getrusage()`.
*   **Physical IOPS (OS-Level):** True hardware-level Input/Output Operations Per Second. Measured using the macOS kernel’s `iostat` cumulative transfer counter (`disk_xfrs`) divided by *Total Time*, revealing the actual request volume hitting the SSD after OS caching.
*   **CPU Utilization (%):** Total compute effort (User + System CPU time) divided by wall-clock duration. Values exceeding 100% indicate successful parallel multi-core utilization by the python worker threads.
