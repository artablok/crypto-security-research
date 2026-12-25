#!/usr/bin/env python3
"""Publication via this historical CLI is disabled (B-05).

Review evidence independently and propose a reviewed working-feed change
through a separate GitHub pull request. Never publish the quarantine.
"""
import sys

if __name__ == "__main__":
    sys.exit("Publication disabled: use a manually reviewed pull request with evidence, reviewer, review time and rationale; no files changed.")
