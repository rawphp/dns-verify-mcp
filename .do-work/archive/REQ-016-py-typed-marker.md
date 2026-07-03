# REQ-016: Add py.typed marker

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** none
**Entry point:**
**Terminal state:**
**Parent:**
**Closure proof:** checkpoint_log:passed commit:f084e36
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** src/dns_verify_mcp/py.typed
**Depends on:**

## Task

Add an empty `py.typed` marker file at `src/dns_verify_mcp/py.typed` (PEP 561) so downstream consumers' type checkers see the package's existing full type hints. Confirm the built wheel includes it (hatchling packages `src/dns_verify_mcp` per `[tool.hatch.build.targets.wheel]`).

## Context

Brief item 8: "py.typed marker missing — you have full type hints but no marker, so downstream consumers can't see them. One empty file, real payoff." The `Typing :: Typed` classifier is added by REQ-015; this REQ is the marker itself.

## Acceptance Criteria

- [x] `src/dns_verify_mcp/py.typed` exists and is empty
- [x] A built wheel contains `dns_verify_mcp/py.typed`

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **runtime** `test -f src/dns_verify_mcp/py.typed && test ! -s src/dns_verify_mcp/py.typed && echo ok`
   - Expected: prints `ok` — marker exists and is empty
2. **build** In a scratch venv: `pip install build && python -m build --wheel && unzip -l dist/*.whl | grep py.typed` (handoff: source tree → wheel contents)
   - Expected: wheel listing shows `dns_verify_mcp/py.typed`
3. **test** `pytest`
   - Expected: full suite green

## Outputs

- src/dns_verify_mcp/py.typed — Empty PEP 561 marker so downstream type checkers see the package's type hints; verified present (0 bytes) in the built wheel.
