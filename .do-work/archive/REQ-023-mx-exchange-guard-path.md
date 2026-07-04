# REQ-023: Path — MX-exchange resolution guard

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** none
**Entry point:** MCP client calls `resolve_mx` on a domain whose MX exchange host resolves to a private/disallowed IP
**Terminal state:** The result is `verdict: "unsafe_resolution"`, `resolves_to_private: true`, with the new distinct reason code `mx_resolves_to_private`; the reason is documented in the README table and the tool docstring
**Parent:**
**Closure proof:** checkpoint_log:passed commit:6ede33c
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** tests/test_server.py
**Depends on:** REQ-024, REQ-025

## Task

Path-unit for brief item 11. Owns closure of the MX-exchange hardening path: after the core guard (REQ-024) and docs/enum sync (REQ-025) land, confirm end-to-end that a `mail_ok`-looking domain whose MX exchange resolves to e.g. `10.0.0.5` comes back `unsafe_resolution` / `mx_resolves_to_private`.

## Context

Brief item 11: "unsafe_resolution checks the domain's A/AAAA, not where its MX host resolves. A mail_ok domain whose MX points internal still slips through — the real hardening for untrusted input." Clarified design: check every MX exchange host's A/AAAA; exchange-triggered hits keep verdict `unsafe_resolution` + `resolves_to_private: true` but carry distinct reason `mx_resolves_to_private`; transient exchange-lookup failures are swallowed (advisory) and never downgrade a verdict.

## Acceptance Criteria

- [x] End-to-end fake-resolver check: domain with public A but MX exchange resolving to `10.0.0.5` returns `verdict == "unsafe_resolution"`, `resolves_to_private == True`, `reason == "mx_resolves_to_private"` — confirmed at resolver.check level (runtime check below, corrected IP) and at the server tool surface (new `tests/test_server.py::test_mx_exchange_private_surfaces_through_tool`)
- [x] A domain whose own A/AAAA is private still returns reason `resolves_to_private` (domain guard wins over exchange guard) — covered by `tests/test_resolver.py::TestMXExchangeGuard::test_domain_own_ip_private_wins_over_mx_guard` (REQ-024)
- [x] `pytest` green — 108 passed, 3 skipped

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
   - **Note (worker finding):** as literally written above, this snippet FAILS — `203.0.113.10` (used as the domain's own "public" A) is TEST-NET-3 (RFC 5737) and Python's `ipaddress.is_global` treats it as non-global, so `_is_disallowed_ip` flags it too. The *domain* guard then trips first with reason `resolves_to_private`, before the exchange guard is ever reached — the snippet can never demonstrate the exchange-guard path as written. Re-run with a genuinely public IP for the domain's own `A` (e.g. `142.250.0.14`, matching the convention already used in `tests/test_resolver.py::TestMXExchangeGuard`) and it passes, printing `mx guard closes the path`. This is a defect in the example literal embedded in this REQ's own verification snippet, not in the implementation (REQ-024/025 code and tests are correct and already use a genuinely public IP).

## Outputs

- tests/test_server.py — New end-to-end test `test_mx_exchange_private_surfaces_through_tool` exercising `resolve_mx` through the FastMCP Client for a public-domain-A / private-MX-exchange case; asserts verdict `unsafe_resolution`, `resolves_to_private: true`, reason `mx_resolves_to_private`. Closes the MX-exchange path-unit with server-tool-level evidence (complements REQ-024's resolver-level tests). Red-then-green verified.

Note: worker flagged that the REQ's own runtime-verification snippet used `203.0.113.10` (RFC 5737 TEST-NET-3, non-global) as the domain's "public" A, which trips the domain guard first; confirmed correct behaviour with a genuinely public IP. No code defect — REQ-024/025 implementation is correct.
