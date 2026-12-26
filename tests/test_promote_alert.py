"""The historical promotion CLI must fail closed without modifying files."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "promote_alert.py"


class PromoteTests(unittest.TestCase):
    def test_all_cli_paths_disabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, q = Path(tmp)/"alerts.json", Path(tmp)/"quarantine.json"
            w.write_bytes(b'[]\n')
            q.write_bytes(b'[{"id":"TEST","review_status":"unverified"}]\n')
            prior = (w.read_bytes(), q.read_bytes())
            env = dict(os.environ, ALERTS_QUARANTINE_FILE=str(q), ALERTS_FILE=str(w))
            for args in ([], ["--id","TEST"], ["--id","TEST","--confirm-reviewed"]):
                with self.subTest(args=args):
                    r = subprocess.run([sys.executable, str(SCRIPT), *args],
                                       capture_output=True, text=True, env=env)
                    self.assertNotEqual(r.returncode, 0)
                    self.assertIn("Publication disabled", r.stderr)
                    self.assertEqual((w.read_bytes(), q.read_bytes()), prior)

    def test_no_files_created_by_promotion(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, q = Path(tmp)/"alerts.json", Path(tmp)/"quarantine.json"
            env = dict(os.environ, ALERTS_QUARANTINE_FILE=str(q), ALERTS_FILE=str(w))
            r = subprocess.run([sys.executable, str(SCRIPT), "--id","TEST","--confirm-reviewed"],
                               capture_output=True, text=True, env=env)
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse(w.exists())
            self.assertFalse(q.exists())


if __name__ == "__main__":
    unittest.main()
