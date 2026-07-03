# REQ-024: resolver — guard where MX exchanges resolve

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** core
**Entry point:**
**Terminal state:**
**Parent:** REQ-023
**Closure proof:** checkpoint_log:passed commit:5dbf52a
**Criteria approved:** agent-drafted
**Priority:** 3
**Size:** M
**Files:** src/dns_verify_mcp/resolver.py, tests/test_resolver.py
**Depends on:**

## Task

In `resolve_domain` (src/dns_verify_mcp/resolver.py), after the existing domain-level resolved-IP guard, add an MX-exchange guard:

- For **every** normalised MX exchange host, resolve A and AAAA via the injected `resolver_fn` and test each address with `_is_disallowed_ip`
- Any disallowed hit → `verdict: "unsafe_resolution"`, `resolves_to_private: true`, and a **new** reason constant `_REASON_MX_UNSAFE = "mx_resolves_to_private"`; the notes should name the offending exchange(s) and IP(s)
- Transient exchange-lookup failures (any `DNSLookupError`) are swallowed — an exchange that fails to resolve never downgrades the verdict (mirrors `_gather_addresses`' advisory rule)
- Ordering: the domain's own A/AAAA guard runs first and wins (reason `resolves_to_private`); the exchange guard runs only if the domain guard passed. Null-MX and NXDOMAIN paths are unaffected (no usable exchanges).

Tests: exchange→private flips mail_ok to unsafe_resolution with the new reason; exchange lookup Timeout is swallowed (still mail_ok); domain-own-IP-private keeps reason `resolves_to_private`; multiple exchanges where only the backup is poisoned still trips the guard.

## Context

Child of path-unit REQ-023 (brief item 11). Clarified design in UR-003 clarifications: all exchanges checked (MX sets are small, typically 1–5; the per-domain TTL cache absorbs repeat checks), distinct reason code so callers can tell exchange-triggered hits from domain-IP hits. Ideate Connector: reuse `_is_disallowed_ip` (resolver.py:85) and the `(a, aaaa)`-gathering pattern of `_gather_addresses` (resolver.py:335) — this is a loop over `mx[].exchange` through existing helpers, not new logic.

## Acceptance Criteria

- [x] A domain with public own-IPs whose MX exchange resolves to a disallowed IP (e.g. `10.0.0.5`) returns `verdict "unsafe_resolution"`, `resolves_to_private: true`, `reason "mx_resolves_to_private"`, and notes naming the exchange and IP
- [x] An exchange whose A/AAAA lookups raise `Timeout`/`ServFail`/`NoAnswer` is skipped silently — a domain with usable MX and public own-IPs stays `mail_ok`
- [x] A domain whose own A/AAAA is disallowed returns reason `resolves_to_private` (not `mx_resolves_to_private`) — domain guard precedence
- [x] With multiple MX records, a disallowed IP on any exchange (including the highest-priority-number backup) trips the guard
- [x] `pytest` green

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `pytest tests/test_resolver.py`
   - Expected: green, including the four new guard scenarios above
2. **test** `pytest`
   - Expected: full suite green (handoff: new verdict path → server docstring/docs tests unaffected until REQ-025)

## Integration

**Reachability:** Runs inside `resolve_domain` (src/dns_verify_mcp/resolver.py:384) after the existing resolved-IP guard (resolver.py:427-435), reached by `resolver.check()` and both server tools.

**Data dependencies:** Reads the normalised MX list built by `_normalise_mx` (src/dns_verify_mcp/resolver.py:322) and the result dict fields `resolves_to_private`/`reason`/`notes` (resolver.py:284-301).

**Service dependencies:** Reuses `_is_disallowed_ip` (src/dns_verify_mcp/resolver.py:85), the injected `ResolverFn` contract (resolver.py:58), and the `_finalise` helper (resolver.py:369); adds a reason constant alongside `_REASON_UNSAFE` (resolver.py:274).

## Outputs

- src/dns_verify_mcp/resolver.py — Added MX-exchange guard after the domain-own-IP guard in `resolve_domain`: loops normalised `mx[].exchange`, resolves A/AAAA via `_gather_addresses`, flags disallowed IPs via `_is_disallowed_ip`; new `_REASON_MX_UNSAFE` (`mx_resolves_to_private`) and note template. Domain guard precedence preserved; transient exchange-lookup failures swallowed.
- tests/test_resolver.py — Extended `FakeResolver` with a backward-compatible `by_name` override map; added `TestMXExchangeGuard` (4 tests): exchange-private-trip, timeout-swallowed, domain-guard-precedence, multi-exchange-backup-poisoned.
