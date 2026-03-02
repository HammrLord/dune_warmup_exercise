"""
Strategy 1: Single Large File

All 100K sub-records written sequentially into ONE binary file.
An index (JSON) maps record_id → (byte_offset, size) for random access.
"""

import os
import json

from generate_data import generate_data_stream
from storage_strategies.base import StorageStrategy

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "single")
DATA_FILE = os.path.join(DATA_DIR, "storage.bin")
INDEX_FILE = os.path.join(DATA_DIR, "index.json")


class SingleFileStrategy(StorageStrategy):
    name = "Single File"
    index_file = INDEX_FILE

    def _write_impl(self):
        os.makedirs(DATA_DIR, exist_ok=True)
        index = {}
        offset = 0
        total_bytes = 0

        with open(DATA_FILE, "wb") as f:
            for record_id, data in generate_data_stream():
                size = len(data)
                index[record_id] = [offset, size]
                f.write(data)
                offset += size
                total_bytes += size

        with open(INDEX_FILE, "w") as f:
            json.dump(index, f)

        return total_bytes

    def _read_sequential_impl(self):
        with open(INDEX_FILE, "r") as f:
            index = json.load(f)

        total_bytes = 0
        with open(DATA_FILE, "rb", buffering=0) as f:
            for record_id_str in sorted(index.keys(), key=int):
                offset, size = index[record_id_str]
                f.seek(offset)
                f.read(size)
                total_bytes += size

        return total_bytes, len(index)

    def _read_random_impl(self, record_ids, index):
        total_bytes = 0
        with open(DATA_FILE, "rb", buffering=0) as f:
            for record_id in record_ids:
                offset, size = index[str(record_id)]
                f.seek(offset)
                f.read(size)
                total_bytes += size

        return total_bytes

    def cleanup(self):
        for path in [DATA_FILE, INDEX_FILE]:
            if os.path.exists(path):
                os.remove(path)
