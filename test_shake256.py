"""Offline examples from NIST CAVS 19.0 and checks for the adapter contract."""
import hashlib
import tempfile
import unittest
from pathlib import Path

from tant_shake256 import digest_chunks, record_digest
from verify import check_case, read_archive

# First two ShortMsg cases and the first 512-bit VariableOut answer.
# Source and archive digest are in verify.py.
EXAMPLES = (
    ("", "46b9dd2b0ba88d13233b3feb743eeb243fcd52ea62b81b82b50c27646ed5762f"),
    ("0f", "aabb07488ff9edd05d6a603b7791b60a16d45093608f1badc0c9cc9a9154f215"),
    ("dc886df3f69c49513de3627e9481db5871e8ee88eb9f99611541930a8bc885e0",
     "00648afbc5e651649db1fd82936b00dbbc122fb4c877860d385c4950d56de7e0"
     "96d613d7a3f27ed8f26334b0ccc1407b41dccb23dfaa529818d1125cd5348092"),
)


class Shake256Checks(unittest.TestCase):
    def test_known_answers(self):
        for msg, reference in EXAMPLES:
            with self.subTest(bits=4 * len(msg)):
                complete = check_case(bytes.fromhex(msg), bytes.fromhex(reference), "sample")
                self.assertEqual(complete, len(reference) == 128)

    def test_empty_stream(self):
        self.assertEqual(digest_chunks(iter(())), record_digest(b""))

    def test_chunk_boundaries(self):
        for size in (1, 63, 64, 65, 135, 136, 137, 271, 272, 273, 65536):
            data = bytes(i % 256 for i in range(size))
            for step in (1, 64, 136, 4096):
                parts = (data[i:i+step] for i in range(0, size, step))
                self.assertEqual(digest_chunks(parts), hashlib.shake_256(data).digest(64))

    def test_bytes_contract(self):
        for invalid in ("text", None, 0, bytearray(b"mutable")):
            with self.assertRaises(TypeError):
                record_digest(invalid)
            with self.assertRaises(TypeError):
                digest_chunks([b"prefix", invalid])

    def test_incorrect_fixture_rejected(self):
        with self.assertRaisesRegex(ValueError, "library output mismatch"):
            check_case(b"", bytes(32), "negative control")

    def test_unexpected_download_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.zip"
            path.write_bytes(b"not a CAVP archive")
            with self.assertRaisesRegex(ValueError, "Unexpected NIST archive"):
                read_archive(path)


if __name__ == "__main__":
    unittest.main()
