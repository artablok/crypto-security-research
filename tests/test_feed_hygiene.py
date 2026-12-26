"""Regression tests for threat-feed hygiene (task B-05, 2026-12-25).

Guards against synthetic/placeholder records re-entering the working
threat-intelligence feeds, and against re-introduction of unattended test
alert generation. History archived under database/archive and alerts/archive
must stay intact.
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

PLACEHOLDER_MARKERS = (
    "ExampleAddress123",
    "Example Scam Token",
    "AUTO_TEST_TOKEN",
    "FAKE_ADDRESS",
    "Automatically detected scam token example",
)

WORKING_FEEDS = (
    REPO_ROOT / "database" / "solana.json",
    REPO_ROOT / "database" / "tron.json",
    REPO_ROOT / "database" / "scam_tokens.json",
    REPO_ROOT / "alerts" / "alerts.json",
)

ARCHIVES = (
    REPO_ROOT / "database" / "archive" / "synthetic-solana-records-2026-12-25.json",
    REPO_ROOT / "alerts" / "archive" / "test-alerts-2026-12-25.json",
)


class FeedHygieneTests(unittest.TestCase):
    def test_working_feeds_contain_no_placeholder_records(self):
        for feed in WORKING_FEEDS:
            text = feed.read_text(encoding="utf-8")
            for marker in PLACEHOLDER_MARKERS:
                self.assertNotIn(marker, text, f"{marker} found in {feed}")

    def _iter_token_dicts(self, feed: Path):
        """Yield token objects across the known feed schemas."""
        data = json.loads(feed.read_text(encoding="utf-8"))
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict):
                if isinstance(item.get("scam_tokens"), list):
                    for token in item["scam_tokens"]:
                        if isinstance(token, dict):
                            yield token
                elif isinstance(item.get("tokens"), list):
                    for token in item["tokens"]:
                        if isinstance(token, dict):
                            yield token
                elif item.get("contract") or item.get("address") or item.get("id"):
                    yield item

    def test_working_feed_records_have_realistic_addresses(self):
        feeds = [f for f in WORKING_FEEDS if f.suffix == ".json"
                 and f.name != "alerts.json"]
        for feed in feeds:
            for token in self._iter_token_dicts(feed):
                # Historical records may store the mint address in
                # "address", "contract" or "id" depending on the era.
                ident = (token.get("address") or token.get("contract")
                         or token.get("id") or "")
                self.assertGreaterEqual(
                    len(ident), 20,
                    f"record without a plausible on-chain identifier in {feed}")

    def test_solana_review_status_is_explicit(self):
        for token in self._iter_token_dicts(WORKING_FEEDS[0]):
            self.assertIn(token.get("review_status"),
                          {"unverified", "curated", "confirmed"})

    def test_working_feeds_are_valid_json(self):
        for feed in WORKING_FEEDS:
            json.loads(feed.read_text(encoding="utf-8"))

    def test_archives_preserve_removed_history(self):
        for archive in ARCHIVES:
            self.assertTrue(archive.exists(), f"archive missing: {archive}")
            data = json.loads(archive.read_text(encoding="utf-8"))
            self.assertTrue(data.get("records") or data.get("alerts"),
                            f"archive empty: {archive}")
            self.assertTrue(data.get("removed_from_working_feed"))

    def test_auto_alert_requires_explicit_address(self):
        with tempfile.TemporaryDirectory() as tmp:
            alerts_file = Path(tmp) / "alerts.json"
            quarantine_file = Path(tmp) / "quarantine.json"
            env = {**os.environ, "PYTHONPATH": str(REPO_ROOT),
                   "ALERTS_QUARANTINE_FILE": str(quarantine_file)}
            result = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "auto_alert.py"),
                 "--alerts-file", str(alerts_file)],
                capture_output=True, text=True, env=env)
            self.assertNotEqual(result.returncode, 0,
                                "auto_alert must fail without --address")
            self.assertFalse(alerts_file.exists(),
                             "no alert file may be created without --address")
            self.assertFalse(quarantine_file.exists())

    def test_auto_alert_with_evidence_creates_only_local_draft(self):
        with tempfile.TemporaryDirectory() as tmp:
            alerts_file = Path(tmp) / "alerts.json"
            quarantine_file = Path(tmp) / "quarantine.json"
            env = {**os.environ, "PYTHONPATH": str(REPO_ROOT),
                   "ALERTS_QUARANTINE_FILE": str(quarantine_file)}
            result = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "auto_alert.py"),
                 "--address", "2" * 32,
                 "--evidence-url", "https://example.invalid/lead",
                 "--alerts-file", str(alerts_file)],
                capture_output=True, text=True, env=env)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertFalse(alerts_file.exists())
            alerts = json.loads(quarantine_file.read_text(encoding="utf-8"))
            self.assertEqual(len(alerts), 1)
            self.assertEqual(alerts[0]["address"], "2" * 32)
            self.assertEqual(alerts[0]["review_status"], "unverified")
            self.assertEqual(alerts[0]["status"], "quarantined")
            self.assertEqual(alerts[0]["risk_level"], "UNASSESSED")


if __name__ == "__main__":
    unittest.main()
