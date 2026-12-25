#!/usr/bin/env python3
"""Create a security alert for a suspicious token address.

Evidence-gated workflow (B-05 final review, 2026-12-25):

- WITHOUT --evidence-url the record is NOT a confirmed threat: it is
  written to the quarantine feed (alerts/quarantine/quarantine.json)
  with review_status "unverified" and must not reach the working feed
  until a human reviews it. The working alerts feed stays untouched.
- WITH --evidence-url the record enters the working feed with
  review_status "curated" and a link to threat evidence. "confirmed" is
  NEVER assigned automatically: it requires a separate manual review,
  and auto_alert.py has no code path that emits it.
- Risk level is never assigned automatically: records carry
  "UNASSESSED" unless an explicit --risk-level is supplied by the
  reviewer.

Safety guarantees (same as scripts/update_database.py): corrupt target
files are backed up (timestamped .bak) and never overwritten; all writes
are atomic (temp file + os.replace).

The script never invents records: an address must be supplied
explicitly. Historically it ran on a schedule without arguments and
appended AUTO_TEST_TOKEN entries; that behavior was removed on
2026-12-25 (task B-05).
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

try:
    from scripts.update_database import BASE58_RE
except ImportError:  # running as a plain script from repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts.update_database import BASE58_RE

DEFAULT_ALERTS_FILE = "alerts/alerts.json"
QUARANTINE_FILE = os.environ.get(
    "ALERTS_QUARANTINE_FILE", "alerts/quarantine/quarantine.json")
RISK_LEVELS = ("LOW", "MEDIUM", "HIGH", "UNASSESSED")


def backup_corrupt(path: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = f"{path}.corrupt-{stamp}.bak"
    shutil.copy2(path, backup)
    return backup


def load_records(path: str) -> list:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError as exc:
        backup = backup_corrupt(path)
        raise SystemExit(
            f"ERROR: {path} is not valid JSON ({exc}); original preserved at {backup}. "
            "No data was lost. Fix or restore the feed manually."
        ) from exc
    if not isinstance(data, list):
        backup = backup_corrupt(path)
        raise SystemExit(
            f"ERROR: {path} root must be a list; original preserved at {backup}. "
            "No data was lost."
        )
    return data


def atomic_write_json(records: list, path: str) -> None:
    directory = os.path.dirname(path) or "."
    os.makedirs(directory, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=directory, prefix=os.path.basename(path) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(records, f, indent=2)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def validate_address(address: str) -> str:
    if not address or not address.strip():
        raise ValueError("address must be a non-empty string")
    if not BASE58_RE.match(address):
        raise ValueError(f"address is not a plausible base58 token address: {address!r}")
    return address


def new_record(address: str, *, review_status: str, status: str,
               evidence_url: str | None, risk_level: str) -> dict:
    record = {
        "id": f"ARTA-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "title": "Suspicious Token Detected",
        "description": f"Suspicious token reported: {address}",
        "risk_level": risk_level,
        "chain": "solana",
        "address": address,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "status": status,
        "review_status": review_status,
    }
    if evidence_url:
        record["evidence_url"] = evidence_url
    return record


def create_alert(address: str, path: str = DEFAULT_ALERTS_FILE,
                 evidence_url: str | None = None,
                 risk_level: str = "UNASSESSED") -> dict:
    """Returns (record, target_path, created_in_working_feed)."""
    validate_address(address)
    if evidence_url == "":
        evidence_url = None
    if evidence_url is not None and not evidence_url.startswith(("https://", "http://")):
        raise ValueError("evidence_url must be an http(s) URL")
    if risk_level not in RISK_LEVELS:
        raise ValueError(f"risk_level must be one of {RISK_LEVELS}")

    if not evidence_url:
        # no evidence -> quarantine, never the working feed
        record = new_record(address, review_status="unverified",
                            status="quarantined", evidence_url=None,
                            risk_level="UNASSESSED")
        target = QUARANTINE_FILE
        records = load_records(target)
        records.append(record)
        atomic_write_json(records, target)
        return record, target, False

    # a bare URL is not verification: the record is curated (link
    # attached, human-reviewed intake), never auto-confirmed
    record = new_record(address, review_status="curated",
                        status="active", evidence_url=evidence_url,
                        risk_level=risk_level)
    records = load_records(path)
    records.append(record)
    atomic_write_json(records, path)
    return record, path, True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", required=True,
                        help="token address the alert is about")
    parser.add_argument("--evidence-url", default=None,
                        help="link to threat evidence (explorer, report, signature). "
                             "Required for the record to enter the working feed.")
    parser.add_argument("--risk-level", default="UNASSESSED", choices=RISK_LEVELS,
                        help="reviewer-assigned risk; never auto-derived")
    parser.add_argument("--alerts-file", default=os.environ.get(
        "ALERTS_FILE", DEFAULT_ALERTS_FILE),
        help="path to the working alerts feed (default: alerts/alerts.json)")
    args = parser.parse_args()
    record, target, in_working = create_alert(
        args.address, args.alerts_file,
        evidence_url=args.evidence_url, risk_level=args.risk_level)
    where = "working feed" if in_working else "QUARANTINE (no evidence; not in working feed)"
    print(f"Alert {record['id']} recorded for {record['address']} -> {where} ({target})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
