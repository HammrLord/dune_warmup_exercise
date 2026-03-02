#!/usr/bin/env python3
"""
DUNE Warm-Up Exercise — Main Entry Point

Usage:
    python3 run.py                        # Full run, cache flush ON
    python3 run.py --strategy single      # Single strategy only
    python3 run.py --no-cache-flush       # Skip sudo purge (warm-cache only)
    python3 run.py --keep-data            # Don't cleanup data/ after benchmark
    python3 run.py --clean                # Clean up all data files
    python3 run.py --charts-only          # Regenerate charts from existing results
"""

import argparse
import sys
import os
import shutil

sys.path.insert(0, os.path.dirname(__file__))


def clean_data():
    data_dir = os.path.join(os.path.dirname(__file__), "data")
    if os.path.exists(data_dir):
        shutil.rmtree(data_dir)
        print("✓ Cleaned data/ directory")
    else:
        print("  Nothing to clean.")


def main():
    parser = argparse.ArgumentParser(
        description="DUNE Fine-Grained Storage Simulation & I/O Benchmark"
    )
    parser.add_argument(
        "--strategy", choices=["single", "chunked", "individual"],
        help="Run only a specific strategy (default: all)",
    )
    parser.add_argument(
        "--no-cache-flush", action="store_true",
        help="Skip OS page cache flushing (warm-cache only, no sudo needed)",
    )
    parser.add_argument(
        "--keep-data", action="store_true",
        help="Don't cleanup data/ after benchmark (useful for inspection)",
    )
    parser.add_argument(
        "--clean", action="store_true",
        help="Remove all generated data files and exit",
    )
    parser.add_argument(
        "--charts-only", action="store_true",
        help="Regenerate charts from existing results",
    )
    args = parser.parse_args()

    if args.clean:
        clean_data()
        return

    if args.charts_only:
        from visualize import generate_all_charts
        generate_all_charts()
        return

    from benchmark import run_all_benchmarks
    from visualize import generate_all_charts
    from storage_strategies import STRATEGIES

    if args.strategy:
        selected = {args.strategy: STRATEGIES[args.strategy]}
    else:
        selected = STRATEGIES

    flush_cache = not args.no_cache_flush

    print("╔══════════════════════════════════════════════════════════╗")
    print("║  DUNE Fine-Grained Storage Simulation — I/O Benchmark  ║")
    print("╚══════════════════════════════════════════════════════════╝")
    print()

    run_all_benchmarks(
        strategies=selected,
        flush_cache=flush_cache,
    )

    generate_all_charts()

    print("\n" + "=" * 60)
    print("  Done! Check results/ for benchmark data and charts.")
    print("=" * 60)


if __name__ == "__main__":
    main()
