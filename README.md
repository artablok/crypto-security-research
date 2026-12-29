# Arta Security Lab — Crypto Security Research

Blockchain threat intelligence from ArtaBlockchain Team: scam-token databases,
a documented feed contract for threat data and automated validation pipelines. (A public commercial Security API is planned but NOT released; the machine-readable feeds below are research data, not a commercial service.)



## Research feeds

| Feed | Scope | Update status |
|---|---|---|
| [`database/solana.json`](./database/solana.json) | Solana scam tokens | Historical research records; CI validates structure |
| [`database/tron.json`](./database/tron.json) | TRON scam tokens | Static dataset |
| [`database/scam_tokens.json`](./database/scam_tokens.json) | Multi-chain | Static dataset |
| [`api/index.json`](./api/index.json) | Feed index | JSON |

Feed status is tracked per feed — see the table above and the
[research log](./research-log.txt).

> **Data hygiene (2026-12-25).** Synthetic/placeholder records
> (`ExampleAddress123`, `Example Scam Token`) were removed from the working
> Solana feed and placeholder alerts (`AUTO_TEST_TOKEN`, `FAKE_ADDRESS`)
> from the working alerts feed. Full history is preserved under
> [`database/archive/`](./database/archive/) and
> [`alerts/archive/`](./alerts/archive/). Working feeds retain historical research records; automated validation
> does not manufacture threat records. CI validation
> proves structural validity, not the accuracy of individual findings.

## Research feed index (not commercial API)

JSON directory:
`https://raw.githubusercontent.com/artablok/crypto-security-research/main/api/index.json`

Use cases: wallet protection, scam detection, token risk scoring, explorer warnings.

## Components

- Database updater — [`scripts/update_database.py`](./scripts/update_database.py), validated daily by GitHub Actions
- Alert pipeline — [`scripts/auto_alert.py`](./scripts/auto_alert.py) (local quarantine only; publication by separately reviewed PR), [`alerts/alerts.json`](./alerts/alerts.json)
- Telegram scanner — [@ArtaSecurityScannerBot](https://t.me/ArtaSecurityScannerBot)
- Dashboard — [arta-security-dashboard](https://github.com/artablok/arta-security-dashboard)

## Ecosystem status

| Component | Status |
|---|---|
| Commercial Security API | Not released |
| Threat database | Research datasets; verification varies |
| Telegram security bot | Active |
| Wallet risk scanner | In development |
| AI security engine | In development |

## Research log

Historical activity log: [`research-log.txt`](./research-log.txt). Automatic timestamps ended in December 2026; the file is kept unchanged.

## Report a scam token

Use the issue template: [Report a scam token](../../issues/new?template=report_scam_token.yml).

## Links

- Website: https://artablockchain.in
- Security page: https://artablockchain.in/security.html
- Telegram: https://t.me/ArtaBlockchain20
- Email: support@artablockchain.in

## Security

See [SECURITY.md](./SECURITY.md).
