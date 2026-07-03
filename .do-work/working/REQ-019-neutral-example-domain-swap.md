# REQ-019: Replace blitzm.com with gmail.com in docs and tests

<!-- claimed-start -->
**Claimed by:** Toms-MacBook-Pro.local.54427
**Claimed at:** 2026-07-03T23:57:53Z
**Heartbeat:** 2026-07-03T23:57:53Z
<!-- claimed-end -->

**UR:** UR-003
**Status:** in-progress
**Created:** 2026-07-04
**Layer:** none
**Entry point:**
**Terminal state:**
**Parent:**
**Closure proof:**
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** README.md, tests/test_resolver.py
**Depends on:**

## Task

Replace every `blitzm.com` occurrence with `gmail.com` in `README.md` (result-schema example: `info@blitzm.com` → `info@gmail.com`, `domain` field, and the example MX exchange if it references blitzm infrastructure) and `tests/test_resolver.py` (normalisation and check tests that use it with fake resolvers). Keep the README example's other illustrative values plausible for gmail.com (e.g. MX exchange `gmail-smtp-in.l.google.com`).

## Context

Brief item 9: "Example domain is a real company. README/schema use blitzm.com (it live-resolves to mail_ok). Swap for a neutral placeholder." Clarified choice: gmail.com — universally recognised, obviously illustrative, and a copy-paste of the README example live-reproduces `mail_ok`. Confirmed footprint (clarifications): README.md + tests/test_resolver.py only; test_docs.py does not pin the example domain.

> ⚠️ This REQ is a blanket find-and-replace. See UR-029 for a prior incident where this pattern corrupted migration prose. Audit hits in changelog/migration/historical contexts before committing.

## Acceptance Criteria

- [ ] No `blitzm` string remains in README.md or tests/
- [ ] README schema example uses `info@gmail.com` / `gmail.com` and remains internally consistent (mx/notes fields plausible)
- [ ] `pytest` green — all swapped tests still pass against their fake resolvers
- [ ] Before committing, run the pre-commit grep: `grep -rniE 'blitzm' README.md tests/ src/ examples/` and confirm every remaining match is intentional (e.g. inside historical text, changelog entries, or migration prose where the legacy form must be preserved).

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `pytest`
   - Expected: full suite green with gmail.com fixtures (handoff: test fixture rename → assertions unchanged)
2. **runtime** `grep -rniE 'blitzm' README.md tests/ src/ examples/ || echo clean`
   - Expected: prints `clean` — zero matches
3. **runtime** Run `grep -rniE 'blitzm' .` (excluding .do-work and .git). For each match, decide: intentional (historical/migration/changelog context) or unintended substitution target. List intentional matches explicitly. Only proceed with commit if all matches are accounted for.
   - Expected: only .do-work-internal references remain (UR briefs quote the old value verbatim — intentional; .do-work is excluded from the public repo by REQ-029)
