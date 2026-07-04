# REQ-025: server + docs — mx_resolves_to_private in reason enum, README, docs test

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** server
**Entry point:**
**Terminal state:**
**Parent:** REQ-023
**Closure proof:** checkpoint_log:passed commit:26cf69f
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** src/dns_verify_mcp/server.py, README.md, tests/test_docs.py
**Depends on:** REQ-024

## Task

Sync the new `mx_resolves_to_private` reason code (REQ-024) across the documented surfaces:

- `resolve_mx` docstring reason-code list (src/dns_verify_mcp/server.py:61-64) — add `mx_resolves_to_private` and extend the `unsafe_resolution` bullet to mention the MX-exchange trigger
- README `### Reason codes` table — new row: `mx_resolves_to_private` | verdict `unsafe_resolution` triggered by an MX exchange host resolving to a disallowed IP; also mention the MX-exchange case in the `unsafe_resolution` verdict-table row
- `tests/test_docs.py::test_readme_documents_reason_codes_and_private_flag` — add `mx_resolves_to_private` to the asserted code list

## Context

Child of path-unit REQ-023. The consumer is another AI agent that branches on documented reason codes — an undocumented code is invisible surface. test_docs.py (tests/test_docs.py:51-59) is the existing docs-drift gate; extending it makes the new code load-bearing.

## Acceptance Criteria

- [x] `resolve_mx` docstring lists `mx_resolves_to_private` among the reason codes and its `unsafe_resolution` bullet covers the MX-exchange trigger
- [x] README reason-codes table has a `mx_resolves_to_private` row and the verdict table's `unsafe_resolution` row mentions MX exchanges
- [x] `test_readme_documents_reason_codes_and_private_flag` asserts `mx_resolves_to_private` and passes
- [x] `pytest` green

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `pytest tests/test_docs.py`
   - Expected: green with the extended reason-code assertion
2. **runtime** `grep -c 'mx_resolves_to_private' README.md src/dns_verify_mcp/server.py`
   - Expected: ≥1 match in each file (handoff: core reason constant → documented agent-facing surface)
3. **test** `pytest`
   - Expected: full suite green

## Integration

**Reachability:** The docstring of the `resolve_mx` tool (src/dns_verify_mcp/server.py:39-68) is the schema text MCP clients read; the README reason table (README.md `### Reason codes`) is the human/agent reference.

**Data dependencies:** Documents the reason constant added by REQ-024 in src/dns_verify_mcp/resolver.py (alongside `_REASON_UNSAFE`, resolver.py:274).

**Service dependencies:** Guarded by `tests/test_docs.py::test_readme_documents_reason_codes_and_private_flag` (tests/test_docs.py:51).

## Outputs

- src/dns_verify_mcp/server.py — `resolve_mx` docstring now lists `mx_resolves_to_private` and its `unsafe_resolution` bullet covers the MX-exchange trigger.
- README.md — Reason-codes table gains an `mx_resolves_to_private` row; the verdict table's `unsafe_resolution` row mentions MX exchange hosts.
- tests/test_docs.py — `test_readme_documents_reason_codes_and_private_flag` now asserts `mx_resolves_to_private` (docs-drift gate covers the new code).
