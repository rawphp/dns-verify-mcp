# REQ-022: server — batch error-fallback dict schema parity (aaaa, reason, resolves_to_private)

<!-- claimed-start -->
**Claimed by:** Toms-MacBook-Pro.local.58623
**Claimed at:** 2026-07-04T00:02:52Z
**Heartbeat:** 2026-07-04T00:02:52Z
<!-- claimed-end -->

**UR:** UR-003
**Status:** in-progress
**Created:** 2026-07-04
**Layer:** server
**Entry point:**
**Terminal state:**
**Parent:** REQ-020
**Closure proof:**
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** src/dns_verify_mcp/server.py, tests/test_server.py
**Depends on:** REQ-021

## Task

Bring the hand-built error-fallback dict in `resolve_mx_batch`'s per-item `except` branch (src/dns_verify_mcp/server.py:110-124) into full schema parity with `resolver._base_result`: it currently omits `reason` and `resolves_to_private`, and after REQ-021 will also omit `aaaa`. Either construct it via `resolver._base_result(...)` (preferred — single source of truth) or add the missing keys. Add a test that forces the fallback branch (e.g. monkeypatched `resolver.check` raising) and asserts the returned item has the exact same key set as a normal result.

## Context

Child of path-unit REQ-020. Ideate Challenger: "the batch-error fallback dict already omits `reason` and `resolves_to_private`; adding `aaaa` only to `_base_result` widens the drift — a consumer indexing `result['aaaa']` on a batch-failed item KeyErrors." Depends on REQ-021 because parity is defined against the post-aaaa `_base_result` shape.

## Acceptance Criteria

- [ ] The batch fallback result's key set is identical to a normal `resolver.check` result's key set (including `aaaa`, `reason`, `resolves_to_private`)
- [ ] A test exercises the fallback branch and asserts key-set equality against `resolver._base_result`'s keys (plus `input`)
- [ ] Fallback semantics unchanged: `verdict: "error"`, `error` message set, one bad item never sinks the batch
- [ ] `pytest` green

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `pytest tests/test_server.py`
   - Expected: green, including the new fallback-parity test
2. **test** `pytest`
   - Expected: full suite green (handoff: fallback dict shape → batch consumers see uniform schema)

## Integration

**Reachability:** Reached via the `resolve_mx_batch` MCP tool (src/dns_verify_mcp/server.py:77, registered at server.py:144) when an individual item raises.

**Data dependencies:** Mirrors the result-dict shape defined by `resolver._base_result` (src/dns_verify_mcp/resolver.py:284); reads `_resolver_label` and `resolver._utc_now_iso` (server.py:120-121).

**Service dependencies:** Extends `resolve_mx_batch`'s existing error isolation (src/dns_verify_mcp/server.py:102-124); no new modules.
