# Public Threat Feed Contract

**Maintained by:** Arta Security Lab  
**Repository:** `artablok/crypto-security-research`  
**Review date:** 5 December 2026

This document describes the public JSON structures currently present in this repository. It is a description of observed files, not a guarantee that every record is complete, independently verified or continuously refreshed.

## Feed index

The current `api/index.json` advertises these public resources:

- Solana token data: `database/solana.json`
- Alert records: `alerts/alerts.json`

The index is a JSON directory document, not a REST service with query parameters, authentication, rate limits or an uptime guarantee.

## Solana dataset

`database/solana.json` is an array of network objects. Each object contains a `network` label and a `scam_tokens` array.

Observed token fields:

| Field | Observed meaning |
|---|---|
| `name` | Display name supplied by the feed |
| `symbol` | Display ticker supplied by the feed |
| `address` | Token address string |
| `type` | Feed classification, such as `Dust Attack` or `Impersonation` |
| `status` | Feed status text |
| `first_detected` | Detection date or year string; formats are not currently uniform |
| `reported_by` | Reporting source label |
| `description` | Explanatory text |

Consumers must identify assets by network and address, never by name or ticker alone. The observed `first_detected` values include both year-only and full-date strings; clients should not assume strict ISO date formatting until the feed is normalized.

## TRON dataset

`database/tron.json` currently contains an array of token objects with fields including `chain`, `name`, `symbol`, `contract`, `decimals`, `type`, `risk`, `flags`, `description`, `recommendation` and `date_added`.

This shape differs from the Solana network-object structure. Consumers should parse each feed according to its own schema rather than assuming a single cross-chain record format.

## Multi-chain dataset

`database/scam_tokens.json` currently contains a top-level object with `last_update`, `source`, `type` and `tokens`. Each observed token record contains `network`, `address`, `symbol` and `risk`.

This is a compact index and does not contain all descriptive fields present in the Solana or TRON datasets.

## Alerts

`alerts/alerts.json` is an array of alert objects. Observed fields include:

- `id`
- `title`
- `description`
- `risk_level`
- `chain`
- `address`
- `date`
- `status`

Alert consumers should deduplicate by alert ID, validate all fields and treat all text as untrusted input. Do not render alert text using unsafe HTML interpolation.

## Data quality and safety notes

On 2026-12-25 the working feeds were cleaned (task B-05): the Solana feed
contained 161 placeholder records (`ExampleAddress123`, "Example Scam
Token") and the alerts feed contained 1005 placeholder alerts
(`AUTO_TEST_TOKEN`, `FAKE_ADDRESS`). These were not valid on-chain threat
indicators and must not be interpreted as verified malicious assets. The
complete removed history is preserved under `database/archive/` and
`alerts/archive/` with provenance metadata; regression tests in
`tests/test_feed_hygiene.py` keep placeholders from re-entering the
working feeds.

Before using these feeds in a production warning, wallet-blocking or automated-response workflow:

1. Remove or isolate demonstration/test records from production feeds.
2. Normalize network identifiers and date formats.
3. Validate addresses against the relevant chain's address format.
4. Define provenance, evidence links, confidence and review status for each finding.
5. Publish explicit freshness timestamps and a correction/removal process.
6. Treat feed content as untrusted input and render it safely.
7. Fail closed for automated high-impact actions when data is missing, stale or malformed.

## Risk interpretation

Feed labels such as `HIGH`, `MEDIUM` and `LOW` are informational screening labels. They are not probabilities, independent audit findings or guarantees of fraud/safety. A missing record does not imply that an asset is safe.

## Change management

Changes to feed schemas should be documented here and accompanied by fixture-based validation tests. Consumers should tolerate unknown fields, but should reject malformed required identifiers and unknown network/address combinations rather than silently misclassifying them.

## Review and evidence schema (2026-12-25, agreed with Claude)

Three review statuses, shared by the token feed and the alert feed:

- `unverified` — unchecked record; kept OUT of the working alert feed
  (quarantine/drafts) until a human reviews it;
- `curated` — reviewed record; not necessarily a confirmed threat;
- `confirmed` — threat confirmed by a source, with evidence attached.

`evidence_url` — string, http(s) URL pointing at threat evidence
(explorer page, report, transaction signature).

Enforcement in `scripts/auto_alert.py`:
- without `--evidence-url` the record goes to `alerts/quarantine/quarantine.json`
  with `review_status: "unverified"`, `status: "quarantined"`, and the
  working feed is never touched;
- with `--evidence-url` the record enters the working feed with
  `review_status: "curated"`, `status: "active"` — a bare link is intake
  evidence, not verification;
- `review_status: "confirmed"` is assigned ONLY through a separate manual
  review of the evidence; auto_alert.py has no code path that emits it;
- risk level is never assigned automatically: `UNASSESSED` unless an
  explicit `--risk-level` is supplied by the reviewer.

Enforcement in `scripts/update_database.py`: `evidence_url` counts as
provenance and must be an http(s) URL; placeholder provenance values
(tbd/unknown/n/a/none/???) are rejected; records with no provenance
metadata and no explicit `review_status` produce a warning, and
`--strict-provenance` turns that into a failure.
