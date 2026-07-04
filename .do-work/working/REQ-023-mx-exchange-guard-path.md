# REQ-023: Path — MX-exchange resolution guard

<!-- claimed-start -->
**Claimed by:** Toms-MacBook-Pro.local.79858
**Claimed at:** 2026-07-04T00:16:41Z
**Heartbeat:** 2026-07-04T00:16:41Z
<!-- claimed-end -->

**UR:** UR-003
**Status:** in-progress
**Created:** 2026-07-04
**Layer:** none
**Entry point:** MCP client calls `resolve_mx` on a domain whose MX exchange host resolves to a private/disallowed IP
**Terminal state:** The result is `verdict: "unsafe_resolution"`, `resolves_to_private: true`, with the new distinct reason code `mx_resolves_to_private`; the reason is documented in the README table and the tool docstring
**Parent:**
**Closure proof:**
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** README.md
**Depends on:** REQ-024, REQ-025

## Task

Path-unit for brief item 11. Owns closure of the MX-exchange hardening path: after the core guard (REQ-024) and docs/enum sync (REQ-025) land, confirm end-to-end that a `mail_ok`-looking domain whose MX exchange resolves to e.g. `10.0.0.5` comes back `unsafe_resolution` / `mx_resolves_to_private`.

## Context

Brief item 11: "unsafe_resolution checks the domain's A/AAAA, not where its MX host resolves. A mail_ok domain whose MX points internal still slips through — the real hardening for untrusted input." Clarified design: check every MX exchange host's A/AAAA; exchange-triggered hits keep verdict `unsafe_resolution` + `resolves_to_private: true` but carry distinct reason `mx_resolves_to_private`; transient exchange-lookup failures are swallowed (advisory) and never downgrade a verdict.

## Acceptance Criteria

- [ ] End-to-end fake-resolver check: domain with public A but MX exchange resolving to `10.0.0.5` returns `verdict == "unsafe_resolution"`, `resolves_to_private == True`, `reason == "mx_resolves_to_private"`
- [ ] A domain whose own A/AAAA is private still returns reason `resolves_to_private` (domain guard wins over exchange guard)
- [ ] `pytest` green

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `pytest`
   - Expected: full suite green including REQ-024/025 tests
2. **runtime** In a venv with the package installed: `python3 -c "
from dns_verify_mcp import resolver
def fake(name, rdtype):
    if name == 'corp.example-target.com':
        return {'MX': [(10,'mx.corp.example-target.com.')], 'A': ['203.0.113.10'], 'AAAA': [], 'TXT': []}[rdtype]
    return {'A': ['10.0.0.5'], 'AAAA': []}[rdtype]
r = resolver.check('corp.example-target.com', fake)
assert r['verdict'] == 'unsafe_resolution' and r['reason'] == 'mx_resolves_to_private' and r['resolves_to_private'] is True, r
print('mx guard closes the path')"` (handoff: MX exchange lookup → verdict override)
   - Expected: prints `mx guard closes the path`
