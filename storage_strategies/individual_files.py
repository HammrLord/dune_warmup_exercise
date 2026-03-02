"""
Strategy 3: Individual Files (one file per sub-record)

Each of the 100K records stored as its own independent file.
Subdirectory structure to avoid filesystem directory-entry limits
and deterministic retrieval.
"""

import os
import shutil

from generate_data import generate_data_stream, NUM_RECORDS
from storage_strategies.base import StorageStrategy

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "individual")


def _record_path(record_id):
    subdir = f"{record_id // 1000:02d}"
    return os.path.join(DATA_DIR, subdir, f"record_{record_id:05d}.bin")


class IndividualFilesStrategy(StorageStrategy):
    name = "Individual Files"

    def _write_impl(self):
        # pre-create subdirectories
        for i in range(NUM_RECORDS // 1000):
            os.makedirs(os.path.join(DATA_DIR, f"{i:02d}"), exist_ok=True)
        total_bytes = 0
        for record_id, data in generate_data_stream():
            path = _record_path(record_id)
            with open(path, "wb") as f:
                f.write(data)
            total_bytes += len(data)

        return total_bytes

    def _read_sequential_impl(self):
        total_bytes = 0
        for record_id in range(NUM_RECORDS):
            with open(_record_path(record_id), "rb", buffering=0) as f:
                data = f.read()
            total_bytes += len(data)

        return total_bytes, NUM_RECORDS

    def _read_random_impl(self, record_ids, index=None):
        total_bytes = 0
        for record_id in record_ids:
            with open(_record_path(record_id), "rb", buffering=0) as f:
                data = f.read()
            total_bytes += len(data)

        return total_bytes

    def cleanup(self):
        if os.path.exists(DATA_DIR):
            shutil.rmtree(DATA_DIR)
