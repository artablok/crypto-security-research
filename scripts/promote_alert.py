#!/usr/bin/env python3
<<<<<<< HEAD
"""Promote a quarantined alert to the working feed after MANUAL review.

This is the only path from quarantine to publication. The reviewer must
have personally verified the evidence; the tool performs no checks of
its own beyond moving the record.
"""
import argparse, json, os, sys, tempfile
from pathlib import Path

QUARANTINE = os.environ.get("ALERTS_QUARANTINE_FILE", "alerts/quarantine/quarantine.json")
WORKING = os.environ.get("ALERTS_FILE", "alerts/alerts.json")

def atomic_write(records, path):
    d = os.path.dirname(path) or "."
    fd, tmp = tempfile.mkstemp(dir=d, prefix=os.path.basename(path) + ".", suffix=".tmp")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(records, f, indent=2)
    os.replace(tmp, path)

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--id", required=True, help="alert id to promote")
    ap.add_argument("--confirm-reviewed", action="store_true",
                    required=True, help="assert that a human reviewed the evidence")
    args = ap.parse_args()
    q = json.loads(Path(QUARANTINE).read_text(encoding="utf-8"))
    match = [r for r in q if r.get("id") == args.id]
    if len(match) != 1:
        sys.exit(f"ERROR: id {args.id} not found uniquely in quarantine")
    rec = match[0]
    rec["review_status"] = "confirmed"
    rec["status"] = "active"
    w = json.loads(Path(WORKING).read_text(encoding="utf-8")) if os.path.exists(WORKING) else []
    w.append(rec)
    atomic_write(w, WORKING)
    atomic_write([r for r in q if r.get("id") != args.id], QUARANTINE)
    print(f"Promoted {args.id} to working feed after manual review.")

if __name__ == "__main__":
    main()
=======
"""Publication via this historical CLI is disabled (B-05).

Review evidence independently and propose a reviewed working-feed change
through a separate GitHub pull request. Never publish the quarantine.
"""
import sys

if __name__ == "__main__":
    sys.exit("Publication disabled: use a manually reviewed pull request with evidence, reviewer, review time and rationale; no files changed.")
>>>>>>> origin/review/b05-quarantine-only-2026-12-25
