#!/usr/bin/env python3
"""Create a security alert for a verified suspicious token address.

The script never invents records: an address must be supplied explicitly.
Historically this script was run on a schedule without arguments and
appended AUTO_TEST_TOKEN entries to the working alerts feed; that behavior
was removed on 2026-12-25 (task B-05).
"""
from __future__ import annotations

import argparse
import json
import os
from datetime import datetime, timezone

DEFAULT_ALERTS_FILE = "alerts/alerts.json"


def load_alerts(path: str) -> list:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return []


def save_alerts(alerts: list, path: str) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(alerts, f, indent=2)


def create_alert(address: str, path: str = DEFAULT_ALERTS_FILE) -> dict:
    if not address or not address.strip():
        raise ValueError("address must be a non-empty string")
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
    }
    alerts.append(new_alert)
    save_alerts(alerts, path)
    return new_alert


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--address", required=True,
                        help="verified token address the alert is about")
    parser.add_argument("--alerts-file", default=os.environ.get(
        "ALERTS_FILE", DEFAULT_ALERTS_FILE),
        help="path to the working alerts feed (default: alerts/alerts.json)")
    args = parser.parse_args()
    alert = create_alert(args.address, args.alerts_file)
    print(f"Alert {alert['id']} recorded for {alert['address']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
