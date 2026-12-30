"""Run the byte-oriented NIST SHAKE256 known-answer checks. Python 3.10+."""
import argparse
import hashlib
import io
import json
import platform
import ssl
import sys
import urllib.request
import zipfile
from collections import Counter
from pathlib import Path

from tant_shake256 import OUTPUT_BYTES, digest_chunks, record_digest

URL = ("https://csrc.nist.gov/CSRC/media/Projects/Cryptographic-Algorithm-"
       "Validation-Program/documents/sha3/shakebytetestvectors.zip")
ARCHIVE_SHA256 = "debfebc3157b3ceea002b84ca38476420389a3bf7e97dc5f53ea4689a16de4c7"
SUITES = {"ShortMsg": 273, "LongMsg": 100, "VariableOut": 1246}
MAX_BYTES = 4 * 1024 * 1024


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_archive(path):
    """Only use the pinned NIST artifact. Do not extract files to disk."""
    request = urllib.request.Request(URL, headers={
        "User-Agent": "Tant-SHAKE256-Conformance/1.0 (+https://github.com/Xaiando/tant-shake256)"
    })
    with (path.open("rb") if path else urllib.request.urlopen(request, timeout=30)) as source:
        data = source.read(MAX_BYTES + 1)
    require(hashlib.sha256(data).hexdigest() == ARCHIVE_SHA256,
            "Unexpected NIST archive. Check the source and version before running.")
    return data


def cases(text, suite):
    headers, case = {}, {}
    number = 0
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("[") and line.endswith("]"):
            if "=" in line:
                field, value = line[1:-1].split("=", 1)
                headers[field.strip()] = int(value)
            continue
        key, value = (x.strip() for x in line.split("=", 1))
        require(key not in case, f"{suite} {number} duplicate {key}")
        case[key] = value
        if key != "Output":
            continue
        label = f"{suite} {number}"
        if suite == "VariableOut":
            require(int(case["COUNT"]) == number, f"{label} counter mismatch")
            bits, outbits = headers["Input Length"], int(case["Outputlen"])
        else:
            bits, outbits = int(case["Len"]), headers["Outputlen"]
        # NIST encodes a zero-bit message with a single placeholder byte.
        if bits == 0:
            require(case["Msg"] == "00", f"{label} invalid empty message")
        msg = bytes.fromhex(case["Msg"]) if bits else b""
        expected = bytes.fromhex(case["Output"])
        require(len(msg) * 8 == bits and len(expected) * 8 == outbits and outbits > 0,
                f"{label} length mismatch")
        yield number, msg, expected
        number += 1
        case = {}
    require(not case and number == SUITES[suite], f"{suite} incomplete case set")


def check_case(msg, expected, label):
    actual = hashlib.shake_256(msg).digest(len(expected))
    require(actual == expected, f"{label} library output mismatch")
    full = record_digest(msg)
    require(len(full) == OUTPUT_BYTES == 64, f"{label} wrapper length mismatch")
    common = min(len(expected), OUTPUT_BYTES)
    require(full[:common] == expected[:common], f"{label} wrapper mismatch")
    # Empty chunks on both sides exercise the streaming API even for short inputs.
    chunks = (b"", msg[:1], msg[1:137], msg[137:], b"")
    require(digest_chunks(iter(chunks)) == full, f"{label} streaming mismatch")
    return common == OUTPUT_BYTES


def verify(data):
    counts = Counter()
    complete = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for suite in SUITES:
            name = f"SHAKE256{suite}.rsp"
            require(archive.namelist().count(name) == 1, f"Expected one copy of {name}")
            for n, msg, expected in cases(archive.read(name).decode("ascii"), suite):
                complete += check_case(msg, expected, f"{suite} {n}")
                counts[suite] += 1
    total = sum(counts.values())
    require(counts == SUITES and complete == 936, "Unexpected test coverage")
    return {
        "result": "pass", "system": platform.system(), "arch": platform.machine(),
        "python": platform.python_version(), "ssl_version": ssl.OPENSSL_VERSION,
        "shake_provider": type(hashlib.shake_256()).__module__,
        "archive_sha256": ARCHIVE_SHA256, "suites": dict(counts),
        "nist_cases": total, "full_64_bytes": complete,
        "shorter_prefix": total - complete, "stream_equivalence": total,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, help="Use the original NIST ZIP offline")
    parser.add_argument("--json", action="store_true", help="Print a machine-readable result")
    args = parser.parse_args()
    result = verify(read_archive(args.archive))
    if args.json:
        print(json.dumps(result, indent=2))
    else:
        print(f"PASS  {result['nist_cases']:,} NIST SHAKE256 cases")
        print(f"      {result['full_64_bytes']} full 64-byte checks, "
              f"{result['shorter_prefix']} shorter prefixes")
        print(f"PASS  {result['stream_equivalence']:,} chunked vs one-shot checks")
        print("Functional checks only. No certification or security rating.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, zipfile.BadZipFile) as exc:
        print(f"FAIL  {exc}", file=sys.stderr)
        sys.exit(1)
