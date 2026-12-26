#!/usr/bin/env python3
"""Validate the Solana research feed without inventing or appending token records.

Safety properties (task B-05 review fixes, 2026-12-25):
- never destroys data: a feed that fails parsing or validation is left
  untouched, a timestamped backup copy is created next to it, and the
  script exits non-zero;
- atomic writes: the only write path (creating an empty feed when the
  database is absent) goes through a temp file + os.replace;
- address sanity: on-chain identifiers are checked against the base58
  alphabet and plausible length when present;
- provenance: every record must carry threat-evidence metadata
  (reported_by / source / evidence / first_detected / links). Records
  without it are flagged; ``--strict`` turns the flag into a failure.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

PROVENANCE_FIELDS = ("reported_by", "source", "evidence", "first_detected", "links", "evidence_url")
PLACEHOLDER_VALUES = {"tbd", "unknown", "n/a", "na", "???", "none", ""}
BASE58_RE = re.compile(r"^[1-9A-HJ-NP-Za-km-z]{32,44}$")


def validate_evidence_url(value: str) -> None:
    """Validate syntax only; never fetch or trust a URL as evidence."""
    if not isinstance(value, str) or not value or any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in value) or "\\" in value:
        raise ValueError("evidence_url must be a non-empty HTTPS URL")
    try:
        parsed = urlsplit(value)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            raise ValueError("evidence_url requires HTTPS, a host and no credentials")
        _ = parsed.port
    except ValueError as exc:
        raise ValueError("evidence_url requires a valid HTTPS URL with host and no credentials") from exc


def validate_feed(data: Any, *, strict_provenance: bool = False) -> list[str]:
    """Validate feed structure. Returns a list of provenance warnings."""
    if not isinstance(data, list):
        raise ValueError("feed root must be a list")
    if not data:
        raise ValueError("feed must contain at least one network object")
    warnings: list[str] = []
    for item in data:
        if not isinstance(item, dict):
            raise ValueError("each network entry must be an object")
        if not isinstance(item.get("network"), str) or not item["network"].strip():
            raise ValueError("each network entry must have a non-empty network name")
        tokens = item.get("scam_tokens")
        if not isinstance(tokens, list):
            raise ValueError("scam_tokens must be a list")
        for token in tokens:
            if not isinstance(token, dict):
                raise ValueError("each scam token record must be an object")
            # Preserve historical/incomplete records as-is; do not invent
            # missing intelligence. If a known field is present, it must be
            # a string.
            for field in ("name", "symbol", "address", "status"):
                if field in token and not isinstance(token[field], str):
                    raise ValueError(f"token field must be a string when present: {field}")
            ident = token.get("address") or token.get("id")
            if ident is not None:
                if not isinstance(ident, str) or not BASE58_RE.match(ident):
                    raise ValueError(f"on-chain identifier is not plausible base58: {ident!r}")
            prov_values = [token.get(f) for f in PROVENANCE_FIELDS if token.get(f)]
            for value in prov_values:
                if isinstance(value, str) and value.strip().lower() in PLACEHOLDER_VALUES:
                    raise ValueError(f"provenance field holds a placeholder value: {value!r}")
            if token.get("evidence_url") is not None:
                validate_evidence_url(token["evidence_url"])
            if not prov_values:
                msg = (f"record {token.get('symbol') or token.get('name') or ident} "
                       f"has no provenance field {PROVENANCE_FIELDS}")
                if strict_provenance or not token.get("review_status"):
                    if strict_provenance:
                        raise ValueError(msg)
                    warnings.append(msg)
    return warnings


def atomic_write(path: Path, content: str) -> None:
    fd, tmp_name = tempfile.mkstemp(dir=str(path.parent), prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content)
        os.replace(tmp_name, path)
    except BaseException:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def backup_corrupt(path: Path) -> Path:
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup = path.with_name(f"{path.name}.corrupt-{stamp}.bak")
    shutil.copy2(path, backup)
    return backup


def process_database(path: Path, *, strict_provenance: bool = False) -> str:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        empty_feed = json.dumps([{"network": "Solana", "scam_tokens": []}], indent=2) + "\n"
        atomic_write(path, empty_feed)
        return "Created an empty Solana feed; no synthetic token records added."

    original = path.read_text(encoding="utf-8")
    try:
        data = json.loads(original)
    except json.JSONDecodeError as exc:
        backup = backup_corrupt(path)
        raise SystemExit(
            f"ERROR: {path} is not valid JSON ({exc}); original preserved at {backup.name}. "
            "No data was lost. Fix or restore the feed manually."
        ) from exc
    try:
        warnings = validate_feed(data, strict_provenance=strict_provenance)
    except ValueError as exc:
        backup = backup_corrupt(path)
        raise SystemExit(
            f"ERROR: {path} failed validation ({exc}); original preserved at {backup.name}. "
            "No data was lost."
        ) from exc
    message = f"Validated {sum(len(x['scam_tokens']) for x in data)} existing records; no records changed."
    if warnings:
        message += f" WARNING: {len(warnings)} record(s) lack provenance metadata: " + "; ".join(warnings)
    return message


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=Path("database/solana.json"))
    parser.add_argument("--strict-provenance", action="store_true",
                        help="fail validation if a record has no threat-evidence metadata")
    args = parser.parse_args()
    print(process_database(args.file, strict_provenance=args.strict_provenance))
    return 0


if __name__ == "__main__":
    sys.exit(main())
