"""Negative and safety tests for the feed validator (B-05 review fixes)."""
import json
import tempfile
import unittest
from pathlib import Path

from scripts.update_database import process_database, validate_feed, BASE58_RE


class ValidatorSafetyTests(unittest.TestCase):
    def test_corrupt_feed_is_backed_up_not_destroyed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "solana.json"
            path.write_text("{ not valid json !!!", encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                process_database(path)
            self.assertIn("No data was lost", str(ctx.exception))
            self.assertEqual(path.read_text(encoding="utf-8"), "{ not valid json !!!")
            backups = list(Path(tmp).glob("solana.json.corrupt-*.bak"))
            self.assertEqual(len(backups), 1)
            self.assertEqual(backups[0].read_text(encoding="utf-8"), "{ not valid json !!!")

    def test_invalid_feed_structure_is_backed_up_not_destroyed(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "solana.json"
            bad = json.dumps([{"network": "Solana", "scam_tokens": "not-a-list"}])
            path.write_text(bad, encoding="utf-8")
            with self.assertRaises(SystemExit) as ctx:
                process_database(path)
            self.assertIn("No data was lost", str(ctx.exception))
            self.assertEqual(path.read_text(encoding="utf-8"), bad)

    def test_plausible_base58_required(self):
        self.assertIsNotNone(BASE58_RE.match("DMfhf8LFSXTBTwpppTMDojXgg3kcJznUmNjkta9cM1Qk"))
        self.assertIsNone(BASE58_RE.match("ExampleAddress123"))
        self.assertIsNone(BASE58_RE.match("short"))
        with self.assertRaises(ValueError):
            validate_feed([{"network": "Solana", "scam_tokens": [
                {"symbol": "BAD", "address": "not!base58", "status": "Active",
                 "reported_by": "lab"}
            ]}])

    def test_missing_provenance_warns_by_default_fails_in_strict(self):
        record = [{"network": "Solana", "scam_tokens": [
            {"symbol": "X", "address": "DMfhf8LFSXTBTwpppTMDojXgg3kcJznUmNjkta9cM1Qk",
             "status": "Active"}]}]
        warnings = validate_feed(record)
        self.assertEqual(len(warnings), 1)
        with self.assertRaises(ValueError):
            validate_feed(record, strict_provenance=True)

    def test_unverified_review_status_is_explicit_not_provenance(self):
        record = [{"network": "Solana", "scam_tokens": [
            {"symbol": "X", "address": "DMfhf8LFSXTBTwpppTMDojXgg3kcJznUmNjkta9cM1Qk",
             "status": "Active", "review_status": "unverified"}]}]
        # explicit review status silences the warning, but strict mode
        # still demands real threat-evidence metadata
        self.assertEqual(validate_feed(record), [])
        with self.assertRaises(ValueError):
            validate_feed(record, strict_provenance=True)

    def test_provenance_markers_rejected(self):
        for marker in ("tbd", "unknown", "n/a", "???"):
            with self.assertRaises(ValueError, msg=marker):
                validate_feed([{"network": "Solana", "scam_tokens": [
                    {"symbol": "X", "address": "DMfhf8LFSXTBTwpppTMDojXgg3kcJznUmNjkta9cM1Qk",
                     "status": "Active", "reported_by": marker}
                ]}])

    def test_atomic_empty_feed_creation(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "database" / "solana.json"
            process_database(path)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                             [{"network": "Solana", "scam_tokens": []}])
            leftovers = list(path.parent.glob("*.tmp"))
            self.assertEqual(leftovers, [])


if __name__ == "__main__":
    unittest.main()
