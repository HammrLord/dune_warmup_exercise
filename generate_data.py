import numpy as np

MIN_SIZE = 1024       
MAX_SIZE = 2048       
NUM_RECORDS = 100_000
SEED = 27
RANDOM_READ_COUNT = 1000

def generate_data_stream():
    rng = np.random.default_rng(SEED)
    sizes = rng.integers(MIN_SIZE, MAX_SIZE + 1, size=NUM_RECORDS, dtype=np.int32)
    for record_id in range(NUM_RECORDS):
        yield record_id, rng.bytes(int(sizes[record_id]))

def get_record_sizes():
    rng = np.random.default_rng(SEED)
    return rng.integers(MIN_SIZE, MAX_SIZE + 1, size=NUM_RECORDS, dtype=np.int32)

def get_random_read_ids():
    rng = np.random.default_rng(SEED)
    return rng.choice(NUM_RECORDS, size=RANDOM_READ_COUNT, replace=False).tolist()

def get_total_data_size():
    return int(get_record_sizes().sum())

if __name__ == "__main__":
    sizes = get_record_sizes()
    print(f"Records:    {NUM_RECORDS:,}")
    print(f"Size range: {sizes.min()} – {sizes.max()} bytes")
    print(f"Total data: {sizes.sum() / 1024 / 1024:.1f} MB")
    print(f"Mean size:  {sizes.mean():.0f} bytes")