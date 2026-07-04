# REQ-026: Add CHANGELOG.md, CONTRIBUTING.md, SECURITY.md

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** none
**Entry point:**
**Terminal state:**
**Parent:**
**Closure proof:** checkpoint_log:passed commit:b8b8adc
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** M
**Files:** CHANGELOG.md, CONTRIBUTING.md, SECURITY.md
**Depends on:**

## Task

Create the three community files:

- **CHANGELOG.md** — Keep-a-Changelog format, with a `0.1.0` entry summarising the initial public release (resolve_mx / resolve_mx_batch, verdicts, reason codes, stdio + authenticated HTTP transports, system/DoH backends, TTL cache)
- **CONTRIBUTING.md** — dev setup (uv venv, `pip install -e '.[dev]'`), test command (`pytest`, `pytest --live` for network smoke tests), lint/type gates (`ruff check .`, `mypy src`), PR expectations (tests required, gates must pass), and the hard project boundary: contributions adding active probing / SMTP / third-party enrichment will be rejected
- **SECURITY.md** — reiterate the safety boundary in the words already used by the codebase: this tool performs **passive DNS resolution only** — it never sends mail, opens SMTP connections, probes hosts, or calls third-party APIs (reuse resolver.py module docstring / README "What it does NOT do" phrasing, guarded by `tests/test_docs.py::test_functional_code_is_grep_clean_of_banned_behaviour`). Include the HTTP-mode expectations (bearer token required, private tunnel, never a public endpoint) and how to report vulnerabilities: GitHub Security Advisories on `rawphp/dns-verify-mcp` (or email tomkaczocha@gmail.com).

## Context

Brief item 6. Ideate Connector: the "passive DNS only, never connects" text exists nearly verbatim in resolver.py's module docstring and README — SECURITY.md should restate standing decisions (decisions.md UR-002 line on the resolved-IP guard), not invent new policy. REQ-027 will append a bearer-token note to SECURITY.md afterwards.

## Acceptance Criteria

- [x] CHANGELOG.md exists in Keep-a-Changelog format with a 0.1.0 release section
- [x] CONTRIBUTING.md exists covering setup, pytest/ruff/mypy gates, and the no-active-probing contribution boundary
- [x] SECURITY.md exists, restates the passive-only boundary and HTTP hardening expectations, and names the reporting channel (GitHub Security Advisories / email)
- [x] `pytest` green

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **runtime** `grep -l "passive" SECURITY.md && grep -il "0.1.0" CHANGELOG.md && grep -il "pytest" CONTRIBUTING.md`
   - Expected: all three files exist and carry their load-bearing content
2. **runtime** `grep -iE "security advisor|tomkaczocha@gmail.com" SECURITY.md`
   - Expected: at least one reporting channel named
3. **test** `pytest`
   - Expected: full suite green

## Outputs

- CHANGELOG.md — Keep-a-Changelog format with a `0.1.0` entry summarising the initial public release surface (resolve_mx/resolve_mx_batch, verdicts, reason codes incl. `mx_resolves_to_private`, `aaaa` field, stdio + authenticated HTTP transports, system/DoH backends, TTL cache).
- CONTRIBUTING.md — uv-based dev setup, `pytest`/`pytest --live`, `ruff check .`/`mypy src` gates, PR expectations, and the hard passive-only contribution boundary (no active probing/SMTP/third-party enrichment).
- SECURITY.md — Restates the passive-only boundary in the codebase's own words, HTTP-mode hardening expectations (bearer token, private tunnel, never public), and reporting channels (GitHub Security Advisories on rawphp/dns-verify-mcp / email). Bearer-token comparison note deliberately left for REQ-027.
