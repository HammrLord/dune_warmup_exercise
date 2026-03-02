"""
Base class for storage strategies.

Each strategy implements the I/O logic only. Timing and metric collection
happen in benchmark.py (separation of concerns).
"""

class StorageStrategy:
    name = "Override Me"
    index_file = None

    def write_all(self):
        """Write all records. Returns dict with total_bytes."""
        total_bytes = self._write_impl()
        return {"total_bytes": total_bytes}

    def read_sequential(self):
        """Read all records sequentially. Returns dict with total_bytes, records_read."""
        total_bytes, records_read = self._read_sequential_impl()
        return {"total_bytes": total_bytes, "records_read": records_read}

    def read_concurrent(self, record_ids, num_workers=4):
        """Read records using multiple threads. Returns dict with total_bytes, records_read."""
        from concurrent.futures import ThreadPoolExecutor
        import functools

        index = self._load_index()
        batch_size = -(-len(record_ids) // num_workers)
        batches = [record_ids[i:i + batch_size] for i in range(0, len(record_ids), batch_size)]

        # Bind the index to the function so map() only needs to pass the batch
        worker_fn = functools.partial(self._read_random_impl, index=index)

        with ThreadPoolExecutor(max_workers=num_workers) as pool:
            total_bytes = sum(pool.map(worker_fn, batches))

        return {"total_bytes": total_bytes, "records_read": len(record_ids)}

    def read_random(self, record_ids):
        """Read specific records. Returns dict with total_bytes, records_read."""
        index = self._load_index()
        total_bytes = self._read_random_impl(record_ids, index=index)
        return {"total_bytes": total_bytes, "records_read": len(record_ids)}

    def _load_index(self):
        """Load the strategy's index file if it exists, returning the dictionary."""
        import json
        import os
        if self.index_file and os.path.exists(self.index_file):
            with open(self.index_file, "r") as f:
                return json.load(f)
        return None

    # Subclass interface
    def _write_impl(self):
        """Write all records. Return total_bytes written."""
        raise NotImplementedError

    def _read_sequential_impl(self):
        """Read all records in order. Return (total_bytes, records_read)."""
        raise NotImplementedError

    def _read_random_impl(self, record_ids):
        """Read specific records. Return total_bytes."""
        raise NotImplementedError

    def cleanup(self):
        """Remove generated data files."""
        raise NotImplementedError

