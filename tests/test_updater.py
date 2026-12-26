"""更新的資安檢查：不能放寬。"""

import hashlib
import unittest
from unittest import mock

import ed25519
import updater
import version as V

SK = bytes(range(32))


class UpdaterTest(unittest.TestCase):
    def test_versions(self):
        self.assertEqual(V.parse_version("v1.20.3"), (1, 20, 3))
        self.assertIsNone(V.parse_version("1.2"))
        with mock.patch.object(V, "VERSION", "1.9.0"):
            self.assertTrue(updater.is_newer("1.10.0"))
            self.assertFalse(updater.is_newer("1.9.0"))
            self.assertFalse(updater.is_newer("1.8.9"))
            self.assertFalse(updater.is_newer("bad"))

    def test_only_github_over_https(self):
        for ok in ("https://api.github.com/x", "https://objects.githubusercontent.com/x"):
            updater._check_url(ok)
        for bad in ("http://github.com/x", "https://github.com.evil.com/x", "https://evilgithubusercontent.com/x",
                    "file:///etc/passwd", "https://github.com@evil.com/"):
            with self.assertRaises(updater.UpdateError, msg=bad):
                updater._check_url(bad)

    def test_ed25519(self):
        pk, sig = ed25519.public_key(SK), ed25519.sign(SK, b"hi")
        self.assertTrue(ed25519.verify(pk, b"hi", sig))
        self.assertFalse(ed25519.verify(pk, b"ho", sig))
        self.assertFalse(ed25519.verify(pk, b"hi", bytes([sig[0] ^ 1]) + sig[1:]))

    def download(self, ver="9.0.0", signed_ver=None, signed_arch=None, data=b"zip", signed_data=None):
        digest = hashlib.sha256(signed_data or data).hexdigest()
        sig = ed25519.sign(SK, updater.signed_message(signed_ver or ver, signed_arch or updater.arch(), digest))
        rel = updater.Release(ver, "", "", "zip", "sig")
        with mock.patch.object(V, "UPDATE_PUBLIC_KEY", ed25519.public_key(SK).hex()), \
                mock.patch.object(updater, "_get", lambda url, limit: sig.hex().encode() if url == "sig" else data):
            updater.download_verified(rel)

    def test_signature_binds_version_arch_and_content(self):
        other = "x86_64" if updater.arch() == "arm64" else "arm64"
        for kw in ({"signed_ver": "8.0.0"}, {"signed_arch": other}, {"signed_data": b"other"}):
            with self.assertRaisesRegex(updater.UpdateError, "簽章", msg=kw):
                self.download(**kw)
        with self.assertRaisesRegex(updater.UpdateError, "較新"):
            self.download(ver="0.0.1")
        with self.assertRaisesRegex(updater.UpdateError, "解壓"):
            self.download()  # 簽章正確才會走到解壓


if __name__ == "__main__":
    unittest.main()
