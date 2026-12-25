import json, os, subprocess, sys, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "promote_alert.py"
ADDR = "DMfhf8LFSXTBTwpppTMDojXgg3kcJznUmNjkta9cM1Qk"

class PromoteTests(unittest.TestCase):
    def _mk(self, tmp):
        w, q = Path(tmp)/"a.json", Path(tmp)/"q.json"
        q.write_text(json.dumps([{"id": "ARTA-X", "address": ADDR, "review_status": "unverified", "status": "quarantined"}]))
        env = dict(os.environ, PYTHONPATH=str(ROOT), ALERTS_QUARANTINE_FILE=str(q), ALERTS_FILE=str(w))
        return w, q, env
    def test_promote_moves_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, q, env = self._mk(tmp)
            r = subprocess.run([sys.executable, str(SCRIPT), "--id", "ARTA-X", "--confirm-reviewed"], capture_output=True, text=True, env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            rec = json.loads(w.read_text())[0]
            self.assertEqual((rec["review_status"], rec["status"]), ("confirmed", "active"))
            self.assertEqual(json.loads(q.read_text()), [])
    def test_promote_requires_explicit_confirmation(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, q, env = self._mk(tmp)
            r = subprocess.run([sys.executable, str(SCRIPT), "--id", "ARTA-X"], capture_output=True, text=True, env=env)
            self.assertNotEqual(r.returncode, 0)
            self.assertFalse(w.exists())
    def test_unknown_id_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            w, q, env = self._mk(tmp)
            r = subprocess.run([sys.executable, str(SCRIPT), "--id", "NOPE", "--confirm-reviewed"], capture_output=True, text=True, env=env)
            self.assertNotEqual(r.returncode, 0)
