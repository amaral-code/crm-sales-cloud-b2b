# B2B sales CRM on Salesforce · NovaTech

[![CI](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/ci.yml/badge.svg)](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/ci.yml) [![Release](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/release.yml/badge.svg)](https://github.com/amaral-code/crm-sales-cloud-b2b/actions/workflows/release.yml) [![Versão](https://img.shields.io/github/v/release/amaral-code/crm-sales-cloud-b2b)](https://github.com/amaral-code/crm-sales-cloud-b2b/releases)

[Português](README.md)

**NovaTech's sales CRM on Salesforce, fully as code.** Object, fields, stages, rules, queues, 4 Flows, reports and dashboard live in `force-app/`, deploy with one command, and are checked in the org by a script that rolls back everything it creates. It is the org where later projects load data, serve scores and build UI.

## Explain it in 1 minute

1. **Problem:** the funnel analysis (projects 09 and 10) showed where NovaTech loses money: proposals without follow-up, stalled deals nobody sees, losses without a reason, hand-typed MRR.
2. **Decision:** use what the platform already has before writing code: Flow instead of Apex, standard fields before custom ones, a Subscription object with a roll-up instead of a typed number, and a **migration-mode custom permission** so the data load does not fight the rules.
3. **Engineering:** versioned metadata deployed by manifest, 49 org-free tests in CI, and a **script that checks the org** (7 rules, the Flows and a 200-record batch) inside a savepoint.
4. **Proof:** 13 of 13 rule cases correct; 200 leads routed with **1 query**; the org matches git in **61 of 61 files**.
5. **What went wrong:** the check found **both lead queues with no members**, caused by the test that banned queue members to keep emails out of the repo. And continuous deployment had never run: the secret was missing, and the job skipped while showing success.

**Measured in the org** ([`medicoes/conferencia.json`](medicoes/conferencia.json)): all 7 rules block the bad record with the right message and let the good one through; lead routing sends 201+ employee companies to Enterprise and the rest to SMB; moving to Proposal creates exactly one high-priority task due in 2 days; the stage-entry date is preserved for migrated records and reset on stage change; R$ 1,290 + R$ 690 active and R$ 490 cancelled subscriptions roll up to **R$ 1,980**; 200 leads routed with 1 query and 342 to 450 ms CPU over 6 runs; 200 opportunities moved to Proposal create 200 tasks with 0 queries; 0 records left behind. The scheduled stalled-deal Flow is active and created 7 tasks over 4 days for 5 stalled deals.

**Findings fixed in the review:** queue members by role (`Gerente_Comercial` and subordinates, the 15 sellers) instead of none, deployed and checked in the org; the test now bans only user members. The project 04 access sweep then showed this repo's seller permission set letting reps edit and delete subscriptions (their own MRR), the migration key, the stage-entry date, the stalled-alert mark and the score inputs; all read-only now, deployed, and the check still passes. Earlier: a validation rule that blocked any edit of overdue deals (now only on change), `LastStageChangeDate` not accepting loads (new field and Flow 4), sellers able to edit the lead score.

## Limits

one Developer Edition org, no sandbox; GitHub Actions deployment does not run until the `SF_AUTH_URL` secret exists; Enterprise and SMB queues share the same people; the scheduled Flow is checked by its output, not by the script; the check runs as an admin (per-role access is checked in project 04).

Rejected alternatives and costs: [`docs/decisoes.md`](docs/decisoes.md). Runbook: [`docs/runbook.md`](docs/runbook.md) (both in Portuguese).

## Usage


```bash
sf org login web --alias novatech
sf project deploy start --manifest manifest/package.xml --target-org novatech --test-level NoTestRun
sf org assign permset --name NovaTech_Vendas --target-org novatech
python scripts/conferir.py   # behaviour check with rollback
python scripts/drift.py      # org vs git
```

## License

MIT
