# Tant SHAKE256

**1,619 NIST cases passed on Windows and Linux.** This repository isolates the
64-byte SHAKE256 call used by Tant so you can check its behavior without
installing the rest of the project.

The [adapter](tant_shake256.py) uses Python's [`hashlib.shake_256`](https://docs.python.org/3/library/hashlib.html#shake-variable-length-digests).
SHAKE256 is the extendable-output function specified in
[NIST FIPS 202](https://csrc.nist.gov/pubs/fips/202/final). Tant chooses a fixed
output of 64 bytes for this interface.

## Run it

Use Python 3.10 or newer with SHAKE256 support. Everything uses the standard library.

```sh
python -m unittest -v
python verify.py
```

The first command runs six offline tests, including three NIST examples. The second
downloads the [original NIST ZIP](https://csrc.nist.gov/CSRC/media/Projects/Cryptographic-Algorithm-Validation-Program/documents/sha3/shakebytetestvectors.zip) into memory,
checks its SHA-256 against the value pinned in [verify.py](verify.py), and compares
the outputs. A failed comparison or an unexpected download exits with an error.

If you already have the ZIP, run the full suite offline with
`python verify.py --archive shakebytetestvectors.zip`. Add `--json` for a machine-readable report.

```python
from tant_shake256 import record_digest, digest_chunks

record = b"flight/42"
assert len(record_digest(record)) == 64
assert digest_chunks([b"flight", b"/", b"42"]) == record_digest(record)
```

Both functions accept bytes. The caller handles serialization. Chunk boundaries
add no bytes, so changing the split preserves the input.

## What the results mean

The [Windows report](results/windows.json) and [Linux report](results/linux.json)
cover the same three byte-oriented NIST CAVS 19.0 suites.

| Check | Result on each system |
| --- | ---: |
| ShortMsg | 273 / 273 |
| LongMsg | 100 / 100 |
| VariableOut | 1,246 / 1,246 |
| All published bytes matched at the requested output length | 1,619 / 1,619 |
| Reference covered all 64 bytes of the Tant result | 936 / 936 |
| Reference covered a shorter prefix of the Tant result | 683 / 683 |
| Streamed and one-shot results agreed on all 64 bytes | 1,619 / 1,619 |

A 32-byte reference can check only the first 32 bytes of a 64-byte result.
The streaming check compares two ways of using the same library. It supplies
no independent reference for the remaining bytes.

The suite excludes Monte Carlo and bit-oriented vectors. These are functional
tests. [NIST describes the role of these vectors](https://csrc.nist.gov/projects/cryptographic-algorithm-validation-program/secure-hashing)
and distinguishes informal checks from formal validation. This release makes
no certification or security-strength claim.

## Replay the interface proofs

[Conformance.lean](Conformance.lean) models a message as selecting an abstract
output stream. Six lemmas cover read lengths, concatenating chunks, and comparing
prefixes. They apply to any such stream. The proof scope ends at the model.
Testing connects these expectations to the Python adapter. The proofs do not
establish the correctness of Python, OpenSSL, or Keccak.

With the Lean 4.37.0 executable on your PATH, run

```sh
python check_proofs.py
```

The script compiles the file in a fresh temporary directory and checks that Lean
reports an empty transitive axiom list for each of the six named theorems.
You can also run `lean -DwarningAsError=true Conformance.lean` directly.

The optional `python check_proofs.py --external --json` needs `leanexport`
(lean4export 3.1.0) and the following executables on your PATH.
It checks that the export includes all six theorem declarations and replays
the same file with `nanoda_bin` (empty permitted axiom list), `leanchecker`,
`leanchecker-paranoid`, `lean4lean`, `con-ron`, and `con-leche`. These are
six checker configurations. The [proof report](results/proofs.json) records
the Lean build, theorem names, source and export hashes, and command results.

## Reproduce the timings

Run `python benchmark.py`. Each row shows median microseconds per call to
produce 64 output bytes. Inputs and 4 KiB chunks are prepared before timing.
One warm-up batch precedes seven measured batches with alternating call order.
The timer includes the Python call and the streaming loop.

| Input | Windows one-shot | Windows chunked | Linux one-shot | Linux chunked |
| --- | ---: | ---: | ---: | ---: |
| 64 B | 0.692 | 0.764 | 0.543 | 0.594 |
| 4 KiB | 7.372 | 8.315 | 7.378 | 7.540 |
| 1 MiB | 1,692.600 | 1,706.987 | 1,706.162 | 1,743.109 |

[Windows samples](results/windows-bench.json) used Python 3.12.10.
[Linux samples](results/linux-bench.json) used Python 3.12.3 under WSL2 on
the same x86-64 machine. Both used the `_hashlib` provider. The figures describe
these local runs and will vary across systems.

## Reporting a discrepancy

Include the suite and case number, the command, Python version, platform,
and the expected and observed result using public test data. Keep private
records and credentials out of reports.
