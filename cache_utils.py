"""
Cache utilities and bias mitigation for fair benchmarking.

Cache flush is ON by default to ensure cold-cache reads measure real disk I/O.
"""

import os
import platform
import subprocess
import shutil


def purge_cache():
    """
    Flush the OS page cache. Runs by default before cold-cache reads.

    macOS: sudo purge
    Linux: sync && sudo sh -c 'echo 3 > /proc/sys/vm/drop_caches'
    """
    system = platform.system()
    try:
        if system == "Darwin":
            subprocess.run(["sudo", "purge"], check=True, capture_output=True, timeout=30)
        elif system == "Linux":
            subprocess.run(["sync"], check=True, capture_output=True)
            subprocess.run(
                ["sudo", "sh", "-c", "echo 3 > /proc/sys/vm/drop_caches"],
                check=True, capture_output=True, timeout=30,
            )
        else:
            print(f"[cache_utils] Unsupported OS: {system}, skipping cache purge")
            return False
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired, FileNotFoundError) as e:
        print(f"[cache_utils] Cache purge failed: {e}")
        return False


def clear_pycache():
    """Remove all __pycache__ directories under the project."""
    project_root = os.path.dirname(__file__)
    removed = 0
    for dirpath, dirnames, _ in os.walk(project_root):
        for dirname in dirnames:
            if dirname == "__pycache__":
                shutil.rmtree(os.path.join(dirpath, dirname))
                removed += 1
    if removed:
        print(f"[cache_utils] Cleared {removed} __pycache__ directories")


def get_system_info():
    """Collect system info for reproducibility."""
    info = {
        "os": platform.system(),
        "os_version": platform.version(),
        "machine": platform.machine(),
        "python_version": platform.python_version(),
        "cpu_count": os.cpu_count(),
    }
    try:
        result = subprocess.run(
            ["diskutil", "info", "/"], capture_output=True, text=True, timeout=5,
        )
        for line in result.stdout.splitlines():
            if "File System Personality" in line:
                info["filesystem"] = line.split(":")[-1].strip()
                break
    except Exception:
        info["filesystem"] = "unknown"
    return info
