"""Time the 64-byte adapter on fixed inputs. No network or third-party packages."""
import hashlib
import json
import platform
import ssl
import statistics
from time import perf_counter_ns

from tant_shake256 import digest_chunks, record_digest

BATCHES = 7
CHUNK_BYTES = 4096
CASES = ((64, 20000), (4096, 2048), (1048576, 8))


def measure(size, calls):
    message = (bytes(range(256)) * ((size + 255) // 256))[:size]
    parts = tuple(message[i:i + CHUNK_BYTES] for i in range(0, size, CHUNK_BYTES))
    expected = hashlib.shake_256(message).digest(64)
    methods = [("one_shot", record_digest, message), ("chunked", digest_chunks, parts)]
    samples = {name: [] for name, _, _ in methods}
    # First batch warms both paths. Reverse the order on alternate batches.
    for batch in range(BATCHES + 1):
        for name, func, data in methods:
            if func(data) != expected:
                raise ValueError(f"{name} disagrees with the reference")
            start = perf_counter_ns()
            for _ in range(calls):
                func(data)
            elapsed = perf_counter_ns() - start
            if batch:
                samples[name].append(elapsed)
        methods.reverse()

    result = {"input_bytes": size, "calls_per_batch": calls, "chunks": len(parts)}
    for name, durations in samples.items():
        ns = statistics.median(durations) / calls
        result[name] = {"batch_ns": durations, "median_us_per_call": round(ns / 1000, 3),
                        "mib_per_s": round(size * 1e9 / (ns * 1048576), 2)}
    return result


if __name__ == "__main__":
    print(json.dumps({
        "system": platform.system(), "arch": platform.machine(),
        "python": platform.python_version(), "ssl_version": ssl.OPENSSL_VERSION,
        "shake_provider": type(hashlib.shake_256()).__module__,
        "warmup_batches": 1, "measured_batches": BATCHES,
        "chunk_bytes": CHUNK_BYTES, "output_bytes": 64,
        "measurements": [measure(*case) for case in CASES],
    }, indent=2))
