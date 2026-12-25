"""Negative and safety tests for scripts/auto_alert.py (B-05 final review).

Core rule under test: a record WITHOUT evidence never enters the working
alerts feed as an active threat; it lands in quarantine as unverified.
Risk level is never auto-assigned (UNASSESSED unless a reviewer passes
--risk-level explicitly).
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCRIPT = REPO_ROOT / "scripts" / "auto_alert.py"
VALID_ADDR = "DMfhf8LFSXTBTwpppTMDojXgg3kcJznUmNjkta9cM1Qk"


def run_cli(*args, env_extra=None):
    env = dict(os.environ)
    env["PYTHONPATH"] = str(REPO_ROOT)
    if env_extra:
        env.update(env_extra)
    return subprocess.run([sys.executable, str(SCRIPT), *args],
                          capture_output=True, text=True, env=env)


class AutoAlertSafetyTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.working = tmp / "alerts.json"
        self.quarantine = tmp / "quarantine.json"
        self.env = {
            "ALERTS_QUARANTINE_FILE": str(self.quarantine),
        }

    def tearDown(self):
        self._tmp.cleanup()

    # --- evidence gating: the mandatory B-05 rule ---

    def test_no_evidence_goes_to_quarantine_not_working_feed(self):
        result = run_cli("--address", VALID_ADDR,
                         "--alerts-file", str(self.working),
                         "--evidence-url", "",  # empty string = absent
                         env_extra=self.env)
        # argparse passes "" as None-like empty -> treat as no evidence
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.working.exists(),
                         "working feed must not be created without evidence")
        quarantined = json.loads(self.quarantine.read_text(encoding="utf-8"))
        self.assertEqual(len(quarantined), 1)
        rec = quarantined[0]
        self.assertEqual(rec["review_status"], "unverified")
        self.assertEqual(rec["status"], "quarantined")
        self.assertEqual(rec["risk_level"], "UNASSESSED")
        self.assertNotIn("evidence_url", rec)

    def test_no_evidence_flag_also_quarantined(self):
        result = run_cli("--address", VALID_ADDR,
                         "--alerts-file", str(self.working),
                         env_extra=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.working.exists())
        self.assertEqual(len(json.loads(self.quarantine.read_text())), 1)

    def test_no_evidence_never_modifies_existing_working_feed(self):
        self.working.write_text("[]", encoding="utf-8")
        result = run_cli("--address", VALID_ADDR,
                         "--alerts-file", str(self.working),
                         env_extra=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.working.read_text(encoding="utf-8"), "[]")

    def test_with_evidence_enters_working_feed_as_confirmed(self):
        result = run_cli("--address", VALID_ADDR,
                         "--evidence-url", "https://solscan.io/token/x",
                         "--alerts-file", str(self.working),
                         env_extra=self.env)
        self.assertEqual(result.returncode, 0, result.stderr)
        alerts = json.loads(self.working.read_text(encoding="utf-8"))
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["review_status"], "curated")
        self.assertEqual(alerts[0]["status"], "active")
        self.assertEqual(alerts[0]["evidence_url"], "https://solscan.io/token/x")
        self.assertEqual(alerts[0]["risk_level"], "UNASSESSED")
        self.assertFalse(self.quarantine.exists())

    def test_risk_level_never_auto_assigned(self):
        run_cli("--address", VALID_ADDR,
                "--evidence-url", "https://solscan.io/token/x",
                "--alerts-file", str(self.working), env_extra=self.env)
        alert = json.loads(self.working.read_text())[0]
        self.assertEqual(alert["risk_level"], "UNASSESSED")
        run_cli("--address", VALID_ADDR,
                "--evidence-url", "https://solscan.io/token/y",
                "--risk-level", "HIGH",
                "--alerts-file", str(self.working), env_extra=self.env)
        alerts = json.loads(self.working.read_text())
        self.assertEqual(alerts[1]["risk_level"], "HIGH")

    def test_invalid_risk_level_rejected(self):
        result = run_cli("--address", VALID_ADDR,
                         "--evidence-url", "https://solscan.io/token/x",
                         "--risk-level", "CRITICAL",
                         "--alerts-file", str(self.working), env_extra=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.working.exists())

    # --- safety parity with update_database.py ---

    def test_corrupt_quarantine_backed_up_not_destroyed(self):
        self.quarantine.write_text("{ not json !!!", encoding="utf-8")
        result = run_cli("--address", VALID_ADDR,
                         "--alerts-file", str(self.working),
                         env_extra=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No data was lost", result.stderr + result.stdout)
        self.assertEqual(self.quarantine.read_text(encoding="utf-8"), "{ not json !!!")
        self.assertTrue(list(Path(self._tmp.name).glob("quarantine.json.corrupt-*.bak")))

    def test_corrupt_working_feed_backed_up_not_destroyed(self):
        self.working.write_text("{ not json !!!", encoding="utf-8")
        result = run_cli("--address", VALID_ADDR,
                         "--evidence-url", "https://solscan.io/token/x",
                         "--alerts-file", str(self.working), env_extra=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("No data was lost", result.stderr + result.stdout)
        self.assertEqual(self.working.read_text(encoding="utf-8"), "{ not json !!!")

    def test_non_base58_address_rejected_everywhere(self):
        for extra in ([], ["--evidence-url", "https://solscan.io/token/x"]):
            result = run_cli("--address", "AUTO_TEST_TOKEN",
                             "--alerts-file", str(self.working), *extra,
                             env_extra=self.env)
            self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.working.exists())
        self.assertFalse(self.quarantine.exists())

    def test_bad_evidence_url_rejected(self):
        result = run_cli("--address", VALID_ADDR, "--evidence-url", "not-a-url",
                         "--alerts-file", str(self.working), env_extra=self.env)
        self.assertNotEqual(result.returncode, 0)
        self.assertFalse(self.working.exists())
        self.assertFalse(self.quarantine.exists())

    def test_atomic_write_leaves_no_temp_files(self):
        run_cli("--address", VALID_ADDR,
                "--evidence-url", "https://solscan.io/token/x",
                "--alerts-file", str(self.working), env_extra=self.env)
        run_cli("--address", VALID_ADDR,
                "--alerts-file", str(self.working), env_extra=self.env)
        leftovers = list(Path(self._tmp.name).glob("*.tmp"))
        self.assertEqual(leftovers, [])

    def test_valid_alert_appends_without_rewriting_history(self):
        prior = [{"id": "ARTA-OLD-1", "address": VALID_ADDR, "status": "active"}]
        self.working.write_text(json.dumps(prior), encoding="utf-8")
        run_cli("--address", VALID_ADDR,
                "--evidence-url", "https://solscan.io/token/x",
                "--alerts-file", str(self.working), env_extra=self.env)
        alerts = json.loads(self.working.read_text(encoding="utf-8"))
        self.assertEqual(len(alerts), 2)
        self.assertEqual(alerts[0]["id"], "ARTA-OLD-1")


if __name__ == "__main__":
    unittest.main()


class ConfirmedNeverAutomaticTests(unittest.TestCase):
    """review_status 'confirmed' requires manual review and can never be
    produced automatically — not even with an evidence URL attached."""

    def test_no_cli_path_emits_confirmed(self):
        with tempfile.TemporaryDirectory() as tmp:
            working = Path(tmp) / "a.json"
            quarantine = Path(tmp) / "q.json"
            env = {**os.environ, "PYTHONPATH": str(REPO_ROOT),
                   "ALERTS_QUARANTINE_FILE": str(quarantine)}
            run_cli("--address", VALID_ADDR,
                    "--evidence-url", "https://solscan.io/token/x",
                    "--alerts-file", str(working), env_extra=env)
            run_cli("--address", VALID_ADDR,
                    "--alerts-file", str(working), env_extra=env)
            statuses = set()
            if working.exists():
                statuses |= {a["review_status"] for a in json.loads(working.read_text())}
            if quarantine.exists():
                statuses |= {a["review_status"] for a in json.loads(quarantine.read_text())}
            self.assertNotIn("confirmed", statuses)
            self.assertTrue(statuses <= {"curated", "unverified"})
