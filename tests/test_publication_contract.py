"""Metadata validation is not an independent verification of a threat."""
import json
import unittest
from datetime import datetime
from pathlib import Path

from scripts.update_database import BASE58_RE, validate_evidence_url

ROOT = Path(__file__).resolve().parents[1]


def validate_public_alerts(records):
    if not isinstance(records, list):
        raise ValueError("working alerts must be a list")
    seen = set()
    for rec in records:
        if not isinstance(rec, dict):
            raise ValueError("alert must be an object")
        for field in ("id", "chain", "address", "reviewed_by", "reviewed_at", "review_rationale"):
            if not isinstance(rec.get(field), str) or not rec[field].strip() or rec[field].strip().lower() in {"unknown", "n/a", "tbd", "none", "auto", "?"}:
                raise ValueError(f"missing review metadata: {field}")
        if rec["id"] in seen:
            raise ValueError("duplicate alert ID")
        seen.add(rec["id"])
        # The existing alert writer and documented feed cover Solana.
        if rec["chain"] != "solana" or not BASE58_RE.fullmatch(rec["address"]):
            raise ValueError("unsupported chain or invalid identifier")
        if rec.get("review_status") != "confirmed" or rec.get("status") != "active":
            raise ValueError("working alerts require confirmed/active status")
        validate_evidence_url(rec.get("evidence_url"))
        reviewed_at = datetime.fromisoformat(rec["reviewed_at"])
        if reviewed_at.tzinfo is None or reviewed_at.utcoffset() is None:
            raise ValueError("reviewed_at must include a timezone")
        if rec.get("risk_level") not in {"LOW", "MEDIUM", "HIGH", "UNASSESSED"}:
            raise ValueError("invalid or absent risk label")


class PublicContractTests(unittest.TestCase):
    def example(self):
        # Fabricated metadata fixture to exercise syntax; no publication.
        return {"id": "fixture", "chain": "solana", "address": "2"*32,
                "reviewed_by": "fixture reviewer", "reviewed_at": "2026-01-01T00:00:00+00:00",
                "review_rationale": "synthetic fixture only", "review_status": "confirmed",
                "status": "active", "risk_level": "UNASSESSED", "evidence_url": "https://example.invalid/fixture"}

    def test_valid_structure_not_truth(self):
        validate_public_alerts([self.example()])

    def test_missing_evidence_and_review_metadata_rejected(self):
        for field in ("evidence_url", "reviewed_by", "reviewed_at", "review_rationale"):
            with self.subTest(field=field):
                record = self.example()
                del record[field]
                with self.assertRaises(ValueError):
                    validate_public_alerts([record])

    def test_unverified_cannot_enter_working_feed(self):
        record = self.example()
        record["review_status"] = "curated"
        with self.assertRaises(ValueError):
            validate_public_alerts([record])

    def test_committed_working_alerts(self):
        validate_public_alerts(json.loads((ROOT / "alerts" / "alerts.json").read_text(encoding="utf-8")))


if __name__ == "__main__":
    unittest.main()
