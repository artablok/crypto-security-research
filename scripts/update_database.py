#!/usr/bin/env python3
"""Validate the Solana research feed without inventing or appending token records.

This maintenance script intentionally does not manufacture sample threat data.
Existing records are left byte-for-byte unchanged. If the database is absent,
an empty, valid feed is created.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def validate_feed(data: Any) -> None:
    if not isinstance(data, list):
        raise ValueError("feed root must be a list")
    if not data:
        raise ValueError("feed must contain at least one network object")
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
            # Preserve historical/incomplete records as-is; do not invent missing
            # intelligence. If a known field is present, it must be a string.
            for field in ("name", "symbol", "address", "status"):
                if field in token and not isinstance(token[field], str):
                    raise ValueError(f"token field must be a string when present: {field}")


def process_database(path: Path) -> str:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        empty_feed = [{"network": "Solana", "scam_tokens": []}]
        path.write_text(json.dumps(empty_feed, indent=2) + "\n", encoding="utf-8")
        return "Created an empty Solana feed; no synthetic token records added."

    original = path.read_text(encoding="utf-8")
    data = json.loads(original)
    validate_feed(data)
    return f"Validated {sum(len(x['scam_tokens']) for x in data)} existing records; no records changed."


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=Path("database/solana.json"))
    args = parser.parse_args()
    print(process_database(args.file))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
