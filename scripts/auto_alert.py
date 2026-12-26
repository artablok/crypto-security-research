#!/usr/bin/env python3
"""Collect an unverified report in a local quarantine (B-05).

A URL is a lead, not verification. This command never publishes or
assigns a risk level. New public alerts require a separately reviewed PR.
The quarantine is ignored by Git and must not be published.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import tempfile
from uuid import uuid4
from datetime import datetime, timezone
from pathlib import Path

try:
    from scripts.update_database import BASE58_RE, validate_evidence_url
except ImportError:  # running as a plain script from repo root
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from scripts.update_database import BASE58_RE, validate_evidence_url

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
    if not BASE58_RE.fullmatch(address):
        raise ValueError(f"address is not a plausible base58 token address: {address!r}")
    return address


def new_record(address: str, *, evidence_url: str | None) -> dict:
    record = {
        "id": f"ARTA-{uuid4().hex}",
        "title": "Unverified token report",
        "description": f"Token reported for review: {address}",
        "risk_level": "UNASSESSED",
        "chain": "solana",
        "address": address,
        "received_at": datetime.now(timezone.utc).isoformat(),
        "status": "quarantined",
        "review_status": "unverified",
    }
    if evidence_url:
        record["evidence_url"] = evidence_url
    return record


def same_path(a: Path, b: Path) -> bool:
    if a.resolve() == b.resolve():
        return True
    try:
        return a.samefile(b)
    except FileNotFoundError:
        return False


def create_alert(address: str, path: str = DEFAULT_ALERTS_FILE,
                 evidence_url: str | None = None,
                 risk_level: str = "UNASSESSED") -> tuple[dict, str, bool]:
    """Collect only. The public working feed is never read or written."""
    validate_address(address)
    if evidence_url == "":
        evidence_url = None
    if evidence_url is not None:
        validate_evidence_url(evidence_url)
    if risk_level != "UNASSESSED":
        raise ValueError("intake cannot assign risk; use UNASSESSED")
    target = Path(QUARANTINE_FILE)
    repo_working = Path(__file__).resolve().parent.parent / DEFAULT_ALERTS_FILE
    for working in (Path(path), Path(DEFAULT_ALERTS_FILE), repo_working,
                    Path(os.environ.get("ALERTS_FILE", DEFAULT_ALERTS_FILE))):
        if same_path(target, working):
            raise ValueError("quarantine must not point to the working feed")
    record = new_record(address, evidence_url=evidence_url)
    records = load_records(str(target))
    records.append(record)
    atomic_write_json(records, str(target))
    return record, str(target), False


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", required=True,
                        help="token address the alert is about")
    parser.add_argument("--evidence-url", default=None,
                        help="optional HTTPS evidence lead; never triggers publication")
    parser.add_argument("--risk-level", default="UNASSESSED", choices=RISK_LEVELS,
                        help="intake accepts UNASSESSED only")
    parser.add_argument("--alerts-file", default=os.environ.get(
        "ALERTS_FILE", DEFAULT_ALERTS_FILE),
        help="working feed path for safety comparison; never written")
    args = parser.parse_args()
    try:
        record, target, _ = create_alert(
            args.address, args.alerts_file,
            evidence_url=args.evidence_url, risk_level=args.risk_level)
    except ValueError as exc:
        parser.error(str(exc))
    print(f"Report {record['id']} stored in local QUARANTINE ({target}); not published.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
