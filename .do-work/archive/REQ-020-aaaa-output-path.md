# REQ-020: Path — IPv6 (aaaa) surfaced in every result

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** none
**Entry point:** MCP client calls the `resolve_mx` or `resolve_mx_batch` tool (src/dns_verify_mcp/server.py)
**Terminal state:** Every returned result object — single call, batch item, and batch error-fallback — contains an `aaaa` field listing the domain's IPv6 addresses, and the README result schema documents it
**Parent:**
**Closure proof:** checkpoint_log:passed commit:e69c5be
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** README.md
**Depends on:** REQ-021, REQ-022

## Task

Path-unit for brief item 10. Owns closure of the "surface IPv6 in output" path: after the core (REQ-021) and server (REQ-022) children land, update the README result-schema example to include the `aaaa` field (e.g. `"aaaa": ["2607:f8b0:4023:c06::1a"]` for the gmail.com example) and confirm the field flows end-to-end.

## Context

Brief item 10: "Surface IPv6 in output. The `a` field is IPv4-only; AAAA is used internally for the guard but never returned. Add an `aaaa` field — users doing their own analysis will want it." Ideate Connector: `_gather_addresses` (resolver.py:335) already returns the AAAA list — the plumbing exists; only the result dict and docs discard it.

## Acceptance Criteria

- [x] README result schema example includes an `aaaa` field consistent with the surrounding example (gmail.com after REQ-019, blitzm.com if REQ-019 hasn't landed yet)
- [x] End-to-end check passes: calling `resolver.check` with a fake resolver returning AAAA records yields a result dict whose `aaaa` field carries those addresses
- [x] `pytest` green

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `pytest`
   - Expected: full suite green, including the new aaaa tests from REQ-021/022
2. **runtime** `python3 -c "import re; t=open('README.md').read(); assert '\"aaaa\"' in t"`
   - Expected: exits 0 — README schema documents the field
3. **runtime** In a venv with the package installed: `python3 -c "
from dns_verify_mcp import resolver
def fake(name, rdtype):
    return {'MX': [(10,'mx.example.net.')], 'A': ['93.184.216.34'], 'AAAA': ['2606:2800:220:1::1'], 'TXT': []}[rdtype]
r = resolver.check('gmail.com', fake)
assert r['aaaa'] == ['2606:2800:220:1::1'], r
print('aaaa flows end-to-end')"` (handoff: resolver dict → tool result surface)
   - Expected: prints `aaaa flows end-to-end`

## Outputs

- README.md — Result-schema JSON example now documents the `aaaa` field (`"aaaa": ["2607:f8b0:4023:c06::1a"]`), consistent with the gmail.com example. Closes the IPv6 path-unit: single-call, batch-item, and batch-error-fallback results all carry `aaaa` (REQ-021/REQ-022) and it is now documented end-to-end.
