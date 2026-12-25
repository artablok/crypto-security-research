#!/usr/bin/env python3
"""Create a security alert for a verified suspicious token address.

Safety properties (B-05 review fixes, 2026-12-25) — same guarantees as
scripts/update_database.py:
- never destroys data: a corrupt alerts file is backed up (timestamped
  .bak) and the script exits non-zero instead of overwriting it;
- atomic writes: temp file + os.replace;
- input sanity: the token address is validated against the base58
  alphabet/length; the alert text is derived, never free-form.

The script never invents records: an address must be supplied explicitly.
Historically it was run on a schedule without arguments and appended
AUTO_TEST_TOKEN entries to the working alerts feed; that behavior was
removed on 2026-12-25 (task B-05).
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


def backup_corrupt(path: str) -> str:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = f"{path}.corrupt-{stamp}.bak"
    shutil.copy2(path, backup)
    return backup


def load_alerts(path: str) -> list:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    except json.JSONDecodeError as exc:
        backup = backup_corrupt(path)
        raise SystemExit(
            f"ERROR: {path} is not valid JSON ({exc}); original preserved at {backup}. "
            "No data was lost. Fix or restore the alerts feed manually."
        ) from exc
    if not isinstance(data, list):
        backup = backup_corrupt(path)
        raise SystemExit(
            f"ERROR: {path} root must be a list; original preserved at {backup}. "
            "No data was lost."
        )
    return data


def save_alerts(alerts: list, path: str) -> None:
    directory = os.path.dirname(path) or "."
    fd, tmp_name = tempfile.mkstemp(dir=directory, prefix=os.path.basename(path) + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(alerts, f, indent=2)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def create_alert(address: str, path: str = DEFAULT_ALERTS_FILE,
                 evidence_url: str | None = None) -> dict:
    if not address or not address.strip():
        raise ValueError("address must be a non-empty string")
    if not BASE58_RE.match(address):
        raise ValueError(f"address is not a plausible base58 token address: {address!r}")
    if evidence_url is not None and not evidence_url.startswith(("https://", "http://")):
        raise ValueError("evidence_url must be an http(s) URL")
    alerts = load_alerts(path)
    new_alert = {
        "id": f"ARTA-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "title": "Suspicious Token Detected",
        "description": f"New suspicious token detected: {address}",
        "risk_level": "MEDIUM",
        "chain": "solana",
        "address": address,
        "date": datetime.now(timezone.utc).strftime("%Y-%m-%d"),
        "status": "active",
        "review_status": "curated",
    }
    if evidence_url:
<<<<<<< Updated upstream
        new_alert["evidence_url"] = evidence_url
    alerts.append(new_alert)
    save_alerts(alerts, path)
    return new_alert
=======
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

    record = new_record(address, review_status="confirmed",
                        status="active", evidence_url=evidence_url,
                        risk_level=risk_level)
    records = load_records(path)
    records.append(record)
    atomic_write_json(records, path)
    return record, path, True
>>>>>>> Stashed changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", required=True,
                        help="verified token address the alert is about")
    parser.add_argument("--evidence-url", default=None,
                        help="optional link to threat evidence (explorer, report)")
    parser.add_argument("--alerts-file", default=os.environ.get(
        "ALERTS_FILE", DEFAULT_ALERTS_FILE),
        help="path to the working alerts feed (default: alerts/alerts.json)")
    args = parser.parse_args()
    alert = create_alert(args.address, args.alerts_file, evidence_url=args.evidence_url)
    print(f"Alert {alert['id']} recorded for {alert['address']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
