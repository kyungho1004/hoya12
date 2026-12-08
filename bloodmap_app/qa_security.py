import unittest, tempfile, os
from pathlib import Path
from unittest.mock import patch
from cryptography.fernet import Fernet, InvalidToken
from secure_storage import seal, unseal
from graph_io import save_encrypted, load_encrypted

class Frame:
    def to_csv(self, index=False): return "ANC\n120\n"

class SecurityQA(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(os.environ, {"BLOODMAP_STORAGE_KEY": Fernet.generate_key().decode()})
        self.env.start(); self.addCleanup(self.env.stop)
    def test_roundtrip(self):
        self.assertEqual(unseal(seal(b"medical", "A"), "A"), b"medical")
    def test_wrong_identity(self):
        with self.assertRaises(ValueError): unseal(seal(b"medical", "A"), "B")
    def test_tamper(self):
        token = seal(b"medical", "A")
        with self.assertRaises(InvalidToken): unseal(b"!" + token[1:], "A")
    def test_missing_key(self):
        with patch.dict(os.environ, {"BLOODMAP_STORAGE_KEY":""}):
            with self.assertRaises(RuntimeError): seal(b"medical", "A")
    def test_wrong_key(self):
        token = seal(b"medical", "A")
        with patch.dict(os.environ, {"BLOODMAP_STORAGE_KEY":Fernet.generate_key().decode()}):
            with self.assertRaises(InvalidToken): unseal(token, "A")
    def test_file_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(save_encrypted("../A", Frame(), d))
            self.assertEqual(path.parent, Path(d))
            self.assertNotIn(b"ANC", path.read_bytes())
            self.assertEqual(load_encrypted("../A", d).decode("utf-8-sig"), "ANC\n120\n")
            self.assertIsNone(load_encrypted("B", d))
            before = path.read_bytes()
            with patch.dict(os.environ, {"BLOODMAP_STORAGE_KEY":""}):
                with self.assertRaises(RuntimeError): save_encrypted("../A", Frame(), d)
            self.assertEqual(path.read_bytes(), before)
if __name__ == "__main__": unittest.main(verbosity=2)
