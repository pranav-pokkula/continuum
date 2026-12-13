import base64
import hashlib
import unittest
from scripts.authenticate import verified_record

HOST = "[127.0.0.1]:2222"
PREFIX = b"\x00\x00\x00\x0bssh-ed25519\x00\x00\x00\x20"
BLOB = PREFIX + bytes(range(32))
ENCODED = base64.b64encode(BLOB).decode()
FP = base64.b64encode(hashlib.sha256(BLOB).digest()).decode().rstrip("=")
ROW = f"{HOST} ssh-ed25519 {ENCODED}"


class HostKeyTest(unittest.TestCase):
    def test_multiline_with_comments_duplicates_and_other_algorithms(self):
        wrong = base64.b64encode(PREFIX + bytes(32)).decode()
        scan = "\n".join(["# SSH banner", "", f"{HOST} ssh-rsa AAAA", f"{HOST} ssh-ed25519 {wrong}",
                          ROW + " guest comment", ROW, "# end"])
        for fp in (FP, "SHA256:" + FP, "  SHA256:" + FP + "  "):
            self.assertEqual(verified_record(scan, 2222, fp), ROW + "\n")

    def test_wrong_endpoint_algorithm_blob_or_digest_does_not_pin(self):
        for scan in (ROW.replace(":2222", ":2223"), ROW.replace("ssh-ed25519", "ssh-rsa"),
                     f"{HOST} ssh-ed25519 !invalid", f"{HOST} ssh-ed25519 QUJD", "# no records"):
            with self.assertRaises(ValueError):
                verified_record(scan, 2222, FP)
        with self.assertRaises(ValueError):
            verified_record(ROW, 2222, base64.b64encode(bytes(32)).decode())

    def test_invalid_fingerprint(self):
        for fp in ("SHA256:", "xxxy", "SHA256:!!!!!!"):
            with self.assertRaises(ValueError):
                verified_record(ROW, 2222, fp)
