# REQ-027: Verify bearer-token compare is constant-time; document or fix

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** server
**Entry point:**
**Terminal state:**
**Parent:**
**Closure proof:** checkpoint_log:passed commit:c5ced03
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** M
**Files:** SECURITY.md, src/dns_verify_mcp/server.py, tests/test_server.py
**Depends on:** REQ-026

## Task

Investigate how FastMCP's `StaticTokenVerifier` (imported in `apply_http_auth`, src/dns_verify_mcp/server.py:183) compares the presented bearer token. Read the installed source (`python -c "import inspect; from fastmcp.server.auth.providers.jwt import StaticTokenVerifier; print(inspect.getsource(StaticTokenVerifier))"` in a venv with `pip install -e .`). Then branch:

- **If the compare is timing-safe** (uses `secrets.compare_digest`/`hmac.compare_digest`, or is a dict-key lookup whose timing doesn't leak token contents usefully): add a short "Bearer token comparison" note to SECURITY.md stating what was verified, against which fastmcp version, and the conclusion.
- **If it is a plain `==` on the token string**: implement a small timing-safe verifier in `server.py` (wrap/replace `StaticTokenVerifier`, using `secrets.compare_digest` against the configured token) and use it in `apply_http_auth`; add a regression test that valid tokens pass and invalid tokens are rejected (reuse the existing HTTP-auth test patterns in tests/test_server.py); still add the SECURITY.md note describing the mitigation.

Either way the note names the exact fastmcp version inspected (pin context: `fastmcp>=3.4,<4`).

## Context

Brief item 12: "Verify the bearer compare is constant-time... Minor behind a tunnel, but security reviewers will look — worth a one-line note either way." Ideate flagged this REQ branches into two very different sizes — the acceptance criteria below cover both branches; only one code path will apply. Depends on REQ-026 (SECURITY.md must exist to receive the note).

## Acceptance Criteria

- [x] The installed `StaticTokenVerifier` source was actually read and the comparison mechanism identified (quote the relevant line(s) in the REQ closure/commit message)
- [x] SECURITY.md contains a "Bearer token comparison" note stating the mechanism, the fastmcp version inspected, and the conclusion (safe as-is, or mitigated in this package)
- [x] If (and only if) the compare was a plain string `==`: `apply_http_auth` now uses a timing-safe compare via `secrets.compare_digest`, and a test proves valid-token-accept / invalid-token-reject through the HTTP app
- [x] `pytest` green

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **runtime** In a venv with the package installed: `python3 -c "import inspect, fastmcp; from fastmcp.server.auth.providers.jwt import StaticTokenVerifier; src = inspect.getsource(StaticTokenVerifier); print(fastmcp.__version__); print(src)"`
   - Expected: prints the version and source; the implementer records the comparison mechanism from it
2. **runtime** `grep -A3 -i "bearer token comparison" SECURITY.md`
   - Expected: note present, naming mechanism + fastmcp version + conclusion
3. **test** `pytest tests/test_server.py`
   - Expected: green — HTTP auth tests (including any new timing-safe-verifier test) pass (handoff: auth verifier → HTTP request acceptance)
4. **test** `pytest`
   - Expected: full suite green

## Integration

**Reachability:** HTTP mode only — `main --http` → `apply_http_auth` (src/dns_verify_mcp/server.py:169-185) sets `app.auth`; requests reach it via the ASGI app from `http_asgi_app` (server.py:188).

**Data dependencies:** Reads `DNS_VERIFY_TOKEN` from the environment (src/dns_verify_mcp/server.py:218); writes the SECURITY.md note (file created by REQ-026).

**Service dependencies:** `fastmcp.server.auth.providers.jwt.StaticTokenVerifier` (imported at src/dns_verify_mcp/server.py:183); existing HTTP-auth tests in tests/test_server.py.

## Outputs

- SECURITY.md — Added a "Bearer token comparison" note: verified the installed `fastmcp==3.4.2` `StaticTokenVerifier.verify_token` compares via a dict-key lookup (`self.tokens.get(token)`), not a plain `==`; documents why hash-based lookup (SipHash, PYTHONHASHSEED-randomized) resists the classic byte-at-a-time timing attack, and the conclusion (safe as-is — no code change applied). No `apply_http_auth`/`server.py` change was required.
