"""
Strategy 2: Chunked Files (1000 sub-records per file)

Every 1000 records grouped into one binary file (100 files total).
An index maps record_id → (chunk_id, offset_within_chunk, size).
"""

import os
import json
from collections import defaultdict

from generate_data import generate_data_stream, NUM_RECORDS
from storage_strategies.base import StorageStrategy

CHUNK_SIZE = 1000
NUM_CHUNKS = NUM_RECORDS // CHUNK_SIZE

DATA_DIR = os.path.join(os.path.dirname(__file__), "..", "data", "chunked")
INDEX_FILE = os.path.join(DATA_DIR, "index.json")


def _chunk_path(chunk_id):
    return os.path.join(DATA_DIR, f"chunk_{chunk_id:03d}.bin")


class ChunkedFilesStrategy(StorageStrategy):
    name = "Chunked Files"
    index_file = INDEX_FILE

    def _write_impl(self):
        """Single-pass write: stream records directly into chunk files."""
        os.makedirs(DATA_DIR, exist_ok=True)
        index = {}
        total_bytes = 0

        current_chunk_id = -1
        offset_in_chunk = 0
        chunk_file = None

        for record_id, data in generate_data_stream():
            target_chunk = record_id // CHUNK_SIZE

            if target_chunk != current_chunk_id:
                # Close previous chunk
                if chunk_file is not None:
                    chunk_file.close()

                current_chunk_id = target_chunk
                offset_in_chunk = 0
                chunk_file = open(_chunk_path(current_chunk_id), "wb")

            size = len(data)
            index[record_id] = [current_chunk_id, offset_in_chunk, size]
            chunk_file.write(data)
            offset_in_chunk += size
            total_bytes += size

        # Close the last chunk
        if chunk_file is not None:
            chunk_file.close()

        with open(INDEX_FILE, "w") as f:
            json.dump(index, f)

        return total_bytes

    def _read_sequential_impl(self):
        with open(INDEX_FILE, "r") as f:
            index = json.load(f)

        by_chunk = defaultdict(list)
        for rid, (cid, offset, size) in index.items():
            by_chunk[cid].append((int(rid), offset, size))

        total_bytes = 0
        records_read = 0

        for chunk_id in range(NUM_CHUNKS):
            records = sorted(by_chunk.get(chunk_id, []), key=lambda x: x[1])
            with open(_chunk_path(chunk_id), "rb", buffering=0) as f:
                for _, offset, size in records:
                    f.seek(offset)
                    f.read(size)
                    total_bytes += size
                    records_read += 1

        return total_bytes, records_read

    def _read_random_impl(self, record_ids, index):
        chunk_groups = defaultdict(list)
        for record_id in record_ids:
            chunk_id, offset, size = index[str(record_id)]
            chunk_groups[chunk_id].append((record_id, offset, size))

        total_bytes = 0
        for chunk_id in sorted(chunk_groups.keys()):
            with open(_chunk_path(chunk_id), "rb", buffering=0) as f:
                for _, offset, size in chunk_groups[chunk_id]:
                    f.seek(offset)
                    f.read(size)
                    total_bytes += size

        return total_bytes

    def cleanup(self):
        for chunk_id in range(NUM_CHUNKS):
            path = _chunk_path(chunk_id)
            if os.path.exists(path):
                os.remove(path)
        if os.path.exists(INDEX_FILE):
            os.remove(INDEX_FILE)
