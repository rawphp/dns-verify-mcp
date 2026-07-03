# REQ-021: resolver — populate aaaa in the result dict

<!-- claimed-start -->
**Claimed by:** Toms-MacBook-Pro.local.15207
**Claimed at:** 2026-07-03T23:16:00Z
**Heartbeat:** 2026-07-03T23:16:00Z
<!-- claimed-end -->

**UR:** UR-003
**Status:** in-progress
**Created:** 2026-07-04
**Layer:** core
**Entry point:**
**Terminal state:**
**Parent:** REQ-020
**Closure proof:**
**Criteria approved:** agent-drafted
**Priority:** 3
**Size:** M
**Files:** src/dns_verify_mcp/resolver.py, tests/test_resolver.py
**Depends on:**

## Task

Add an `"aaaa": []` key to `_base_result` in `src/dns_verify_mcp/resolver.py` and populate it everywhere the result is built:

- `resolve_domain`: it already calls `_gather_addresses` (which returns the AAAA list) — assign `result["aaaa"] = aaaa` alongside the existing `result["a"] = a`
- the null-MX branch (currently `a, _aaaa, _ = _gather_addresses(...)` discards AAAA) — populate both
- error/skip paths inherit the empty default from `_base_result`

Add tests: aaaa populated on mail_ok/no_mail/null_mx paths, empty list on error/skip paths, and cache round-trip preserves it.

## Context

Child of path-unit REQ-020 (brief item 10). `_gather_addresses` (resolver.py:335-353) already returns `(a, aaaa, resolves)`; the AAAA list is used by the resolved-IP guard (resolver.py:427) but discarded from the output. This is surfacing existing data, not new resolution logic.

## Acceptance Criteria

- [ ] `_base_result` includes `"aaaa": []` and `resolve_domain` populates it with the AAAA list from `_gather_addresses` on all verdict paths, including the null-MX branch
- [ ] A fake-resolver test asserts `check()` returns the injected AAAA addresses in `result["aaaa"]` for a mail_ok domain, and `[]` when the resolver raises for AAAA
- [ ] Skip/error results carry `"aaaa": []` (not a missing key)
- [ ] `pytest` green

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `pytest tests/test_resolver.py`
   - Expected: green, including new aaaa assertions
2. **test** `pytest`
   - Expected: full suite green (handoff: result-dict shape change → server/docs tests unaffected)

## Integration

**Reachability:** Reached via `resolver.check()` → `resolve_domain()` (src/dns_verify_mcp/resolver.py:384,445), which `server.py`'s `resolve_mx`/`resolve_mx_batch` tools call.

**Data dependencies:** Reads the AAAA list already returned by `_gather_addresses` (src/dns_verify_mcp/resolver.py:335); writes the result dict built by `_base_result` (src/dns_verify_mcp/resolver.py:284).

**Service dependencies:** None beyond the existing injected `resolver_fn` contract (ResolverFn, src/dns_verify_mcp/resolver.py:58).
