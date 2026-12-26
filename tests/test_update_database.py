import json
import tempfile
import unittest
from pathlib import Path

from scripts.update_database import process_database, validate_feed


class ResearchFeedUpdateTests(unittest.TestCase):
    def test_existing_feed_is_not_modified(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "solana.json"
            original = json.dumps([{
                "network": "Solana",
                "scam_tokens": [{
                    "name": "Reported token", "symbol": "RPT",
                    "address": "DMfhf8LFSXTBTwpppTMDojXgg3kcJznUmNjkta9cM1Qk", "status": "Active",
                    "reported_by": "test"
                }]
            }], indent=2) + "\n"
            path.write_text(original, encoding="utf-8")
            message = process_database(path)
            self.assertEqual(path.read_text(encoding="utf-8"), original)
            self.assertIn("1 existing records", message)
            self.assertNotIn("Example Scam Token", path.read_text(encoding="utf-8"))
    def test_missing_feed_creates_empty_structure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "database" / "solana.json"
            process_database(path)
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")),
                             [{"network": "Solana", "scam_tokens": []}])

    def test_invalid_schema_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_feed([{"network": "Solana", "scam_tokens": "not-a-list"}])

    def test_incomplete_legacy_record_is_preserved(self):
        # Historical entries may be incomplete; validation must not fabricate fields.
        legacy = [{"network": "Solana", "scam_tokens": [
            {"symbol": "OLD", "status": "Active"}
        ]}]
        validate_feed(legacy)
        self.assertNotIn("name", legacy[0]["scam_tokens"][0])
        self.assertNotIn("address", legacy[0]["scam_tokens"][0])

    def test_invalid_record_field_type_is_rejected(self):
        with self.assertRaises(ValueError):
            validate_feed([{"network": "Solana", "scam_tokens": [
                {"name": ["not", "text"], "symbol": "BAD", "status": "Active"}
            ]}])


if __name__ == "__main__":
    unittest.main()
