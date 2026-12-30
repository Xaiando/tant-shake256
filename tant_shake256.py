"""The standard SHAKE256 call used by Tant, isolated from application code."""
from collections.abc import Iterable
from hashlib import shake_256

OUTPUT_BYTES = 64


def record_digest(record: bytes) -> bytes:
    """Return exactly 64 bytes. Input is already serialized by the caller."""
    if type(record) is not bytes:
        raise TypeError("bytes required")
    return shake_256(record).digest(OUTPUT_BYTES)


def digest_chunks(chunks: Iterable[bytes]) -> bytes:
    """Hash the concatenation, with no delimiters or length fields."""
    state = shake_256()
    for chunk in chunks:
        if type(chunk) is not bytes:
            raise TypeError("bytes required")
        state.update(chunk)
    return state.digest(OUTPUT_BYTES)
