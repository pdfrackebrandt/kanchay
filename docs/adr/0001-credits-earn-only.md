# 0001: Credits can be earned but not bought

Status: accepted (locked product decision, see docs/OWNER_DECISIONS.md).

## Context
`platform/core.py` keeps a credit ledger (`credit_lots`, `credit_events`) used to pay for verification runs.

## Decision
Credits are only granted (starter grants, refereeing rewards, institution prepay). There is deliberately no function that lets a user buy credits.

## Consequences
No payment code path exists in the platform core, so no money can be taken by it. Adding a purchase path needs a fresh owner decision.
