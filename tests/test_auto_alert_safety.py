"""Negative and safety tests for scripts/auto_alert.py (B-05 review fixes)."""
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "auto_alert.py"
VALID_ADDR = "DMfhf8LFSXTBTwpppTMDojXgg3kcJznUmNjkta9cM1Qk"


def run_cli(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True)


class AutoAlertSafetyTests(unittest.TestCase):
    def test_corrupt_alerts_file_is_backed_up_not_destroyed(self):
        with tempfile.TemporaryDirectory() as tmp:
            alerts_file = Path(tmp) / "alerts.json"
            alerts_file.write_text("{ not json !!!", encoding="utf-8")
            result = run_cli("--address", VALID_ADDR, "--alerts-file", str(alerts_file))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("No data was lost", result.stderr + result.stdout)
            self.assertEqual(alerts_file.read_text(encoding="utf-8"), "{ not json !!!")
            backups = list(Path(tmp).glob("alerts.json.corrupt-*.bak"))
            self.assertEqual(len(backups), 1)

    def test_non_list_alerts_file_is_backed_up_not_destroyed(self):
        with tempfile.TemporaryDirectory() as tmp:
            alerts_file = Path(tmp) / "alerts.json"
            alerts_file.write_text(json.dumps({"not": "a list"}), encoding="utf-8")
            result = run_cli("--address", VALID_ADDR, "--alerts-file", str(alerts_file))
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("No data was lost", result.stderr + result.stdout)
            self.assertTrue(list(Path(tmp).glob("alerts.json.corrupt-*.bak")))

    def test_non_base58_address_rejected_and_no_file_created(self):
        with tempfile.TemporaryDirectory() as tmp:
            alerts_file = Path(tmp) / "alerts.json"
            result = run_cli("--address", "AUTO_TEST_TOKEN",
                             "--alerts-file", str(alerts_file))
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(alerts_file.exists())

    def test_atomic_write_leaves_no_temp_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            alerts_file = Path(tmp) / "alerts.json"
            result = run_cli("--address", VALID_ADDR, "--alerts-file", str(alerts_file))
            self.assertEqual(result.returncode, 0, result.stderr)
            alerts = json.loads(alerts_file.read_text(encoding="utf-8"))
            self.assertEqual(len(alerts), 1)
            self.assertEqual(list(Path(tmp).glob("*.tmp")), [])
            self.assertEqual(alerts[0]["review_status"], "curated")

    def test_valid_alert_appends_without_rewriting_history(self):
        with tempfile.TemporaryDirectory() as tmp:
            alerts_file = Path(tmp) / "alerts.json"
            prior = [{"id": "ARTA-OLD-1", "address": VALID_ADDR, "status": "active"}]
            alerts_file.write_text(json.dumps(prior), encoding="utf-8")
            result = run_cli("--address", VALID_ADDR,
                             "--evidence-url", "https://solscan.io/token/x",
                             "--alerts-file", str(alerts_file))
            self.assertEqual(result.returncode, 0, result.stderr)
            alerts = json.loads(alerts_file.read_text(encoding="utf-8"))
            self.assertEqual(len(alerts), 2)
            self.assertEqual(alerts[0]["id"], "ARTA-OLD-1")
            self.assertEqual(alerts[1]["evidence_url"], "https://solscan.io/token/x")

    def test_bad_evidence_url_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            alerts_file = Path(tmp) / "alerts.json"
            result = run_cli("--address", VALID_ADDR,
                             "--evidence-url", "not-a-url",
                             "--alerts-file", str(alerts_file))
            self.assertNotEqual(result.returncode, 0)
            self.assertFalse(alerts_file.exists())


if __name__ == "__main__":
    unittest.main()
