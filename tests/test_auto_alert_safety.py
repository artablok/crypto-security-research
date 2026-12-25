"""B-05: offline regression tests for quarantine-only intake."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "auto_alert.py"
ADDRESS = "2" * 32  # synthetic, never published or queried


class IntakeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.working = self.root / "alerts.json"
        self.quarantine = self.root / "quarantine.json"
        self.env = {**os.environ, "PYTHONPATH": str(ROOT),
                    "ALERTS_QUARANTINE_FILE": str(self.quarantine),
                    "ALERTS_FILE": str(self.working)}

    def run_intake(self, *args, env=None, address=ADDRESS):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--address", address,
             "--alerts-file", str(self.working), *args],
            cwd=self.root, env=env or self.env, capture_output=True, text=True)

    def test_missing_and_empty_evidence_are_quarantined(self):
        for args in ([], ["--evidence-url", ""]):
            result = self.run_intake(*args)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.assertFalse(self.working.exists())
        records = json.loads(self.quarantine.read_text())
        self.assertEqual(len(records), 2)
        self.assertEqual(len({r["id"] for r in records}), 2)
        for rec in records:
            self.assertEqual((rec["review_status"], rec["status"], rec["risk_level"]),
                             ("unverified", "quarantined", "UNASSESSED"))
            self.assertNotIn("evidence_url", rec)
            self.assertNotIn("date", rec)
            self.assertIn("received_at", rec)

    def test_url_stays_in_quarantine_and_does_not_change_working(self):
        self.working.write_bytes(b'[]\n')
        result = self.run_intake("--evidence-url", "https://example.invalid/lead")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(self.working.read_bytes(), b'[]\n')
        rec = json.loads(self.quarantine.read_text())[0]
        self.assertEqual(rec["evidence_url"], "https://example.invalid/lead")
        self.assertEqual((rec["review_status"], rec["status"], rec["risk_level"]),
                         ("unverified", "quarantined", "UNASSESSED"))

    def test_invalid_urls_leave_both_files_untouched(self):
        for value in ("https://", "not-a-url", "http://example.invalid", "https:///path",
                      "https://user:pass@example.invalid", "https://example.invalid:bad",
                      "https://example.invalid/a b"):
            with self.subTest(value=value):
                self.assertNotEqual(self.run_intake("--evidence-url", value).returncode, 0)
                self.assertFalse(self.working.exists())
                self.assertFalse(self.quarantine.exists())

    def test_risk_cannot_be_assigned_at_intake(self):
        for risk in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
            for extra in ([], ["--evidence-url", "https://example.invalid/lead"]):
                with self.subTest(risk=risk, extra=extra):
                    self.assertNotEqual(self.run_intake("--risk-level", risk, *extra).returncode, 0)
        self.assertFalse(self.working.exists())
        self.assertFalse(self.quarantine.exists())

    def test_high_with_empty_host_reproducer(self):
        self.assertNotEqual(self.run_intake("--evidence-url", "https://", "--risk-level", "HIGH").returncode, 0)
        self.assertFalse(self.working.exists())
        self.assertFalse(self.quarantine.exists())

    def test_invalid_addresses_rejected(self):
        for bad in ("AUTO_TEST_TOKEN", "short", ADDRESS + "\n"):
            self.assertNotEqual(self.run_intake(address=bad).returncode, 0)
        self.assertFalse(self.quarantine.exists())

    def test_corrupt_quarantine_preserved_and_backed_up(self):
        for payload in (b'{ broken', b'{"x":1}'):
            with self.subTest(payload=payload):
                self.quarantine.write_bytes(payload)
                r = self.run_intake()
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual(self.quarantine.read_bytes(), payload)
                self.assertTrue(any(x.read_bytes() == payload for x in self.root.glob("quarantine.json.corrupt-*.bak")))
                self.assertFalse(self.working.exists())

    def test_corrupt_working_feed_never_read_or_written(self):
        self.working.write_bytes(b'{ broken')
        self.assertEqual(self.run_intake("--evidence-url", "https://example.invalid/lead").returncode, 0)
        self.assertEqual(self.working.read_bytes(), b'{ broken')
        self.assertFalse(list(self.root.glob("alerts.json.corrupt-*.bak")))

    def test_path_cannot_alias_working_feed(self):
        self.working.write_bytes(b'[]')
        env = {**self.env, "ALERTS_QUARANTINE_FILE": str(self.working)}
        self.assertNotEqual(self.run_intake(env=env).returncode, 0)
        self.assertEqual(self.working.read_bytes(), b'[]')

    def test_quarantine_symlink_cannot_alias_working_feed(self):
        self.working.write_bytes(b'[]')
        try:
            self.quarantine.symlink_to(self.working)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks unavailable")
        self.assertNotEqual(self.run_intake().returncode, 0)
        self.assertEqual(self.working.read_bytes(), b'[]')

    def test_atomic_append_keeps_existing_record(self):
        prior = [{"id": "historical-local-draft"}]
        self.quarantine.write_text(json.dumps(prior))
        self.assertEqual(self.run_intake().returncode, 0)
        result = json.loads(self.quarantine.read_text())
        self.assertEqual(result[0], prior[0])
        self.assertEqual(len(result), 2)
        self.assertEqual(list(self.root.glob("*.tmp")), [])
        self.assertFalse(self.working.exists())


if __name__ == "__main__":
    unittest.main()
