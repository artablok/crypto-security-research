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
Token") and the alerts feed contained 1007 placeholder alerts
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

## Review and evidence schema (2026-12-25)

- `unverified` — an unchecked report. Local quarantine only for new alerts.
- `curated` — a collected or reviewed research record, not a confirmed threat.
  Historical token datasets may include incomplete or curated records.
- `confirmed` — evidence has actually been reviewed by a human. A URL alone
  or a command-line flag does not establish a threat.

**Intake:** `scripts/auto_alert.py` always writes to the local, Git-ignored
`alerts/quarantine/quarantine.json` (or its configured quarantine path),
even when a URL is supplied. Every report is `unverified`, `quarantined`,
`UNASSESSED`; `received_at` is intake time, not detection date. It rejects
assessed risk and malformed evidence URLs. URL validation is syntactic only:
HTTPS, nonempty host, no credentials. It does not open or verify the URL.

**Publication:** `scripts/promote_alert.py` is disabled. Publish new alerts
only through a separately reviewed pull request after checking that the
evidence supports the exact network/address and finding. An independent
reviewer must accept the change before merge. A public alert requires an ID,
a network and plausible address, `review_status: "confirmed"`,
`status: "active"`, an HTTPS `evidence_url`, `reviewed_by`, a timezone-aware
ISO-8601 `reviewed_at`, and `review_rationale` explaining the evidence.
Risk is an explicitly assessed value or `UNASSESSED`; no risk inference from
a URL. Do not invent discovery dates or put secrets or personal data in a
public report. Do not commit the quarantine. CI checks the required metadata,
not the truth of the evidence or identity of the reviewer.

`scripts/update_database.py` validates evidence URL syntax in the token
dataset and warns about missing provenance (strict mode rejects it).


## Historical record status (final acceptance)

All 23 retained Solana records are historical research records explicitly
marked `review_status: unverified` pending independent evidence review.
Past manual investigation is owner-reported; the retained original
classification and status fields are historical source metadata, not
current independently confirmed threat verdicts. Do not treat them as
automatic blocking or safety decisions.

The separate archives preserve 1,168 test records: 161 Solana synthetic
fixtures and 1,007 placeholder alerts. These must never be presented as
live or independently confirmed threats. Original record fields and
archives are preserved. Confirmation requires separate manual evidence
review under the publication schema above.
