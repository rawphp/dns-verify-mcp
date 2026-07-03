# REQ-017: Add ruff + mypy config and bring codebase to zero findings

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** none
**Entry point:**
**Terminal state:**
**Parent:**
**Closure proof:** checkpoint_log:passed commit:7cfa193
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** M
**Files:** pyproject.toml, src/dns_verify_mcp/resolver.py, src/dns_verify_mcp/server.py, src/dns_verify_mcp/__init__.py, tests/*.py
**Depends on:**

## Task

Add `[tool.ruff]` and `[tool.mypy]` configuration to `pyproject.toml` and fix every finding so both gates pass clean:

- ruff: sensible lint selection (at minimum `E`, `F`, `W`, `I`, `UP`, `B`), line length matching the existing code style (~100)
- mypy: `python_version = "3.10"`, strict-leaning settings appropriate for a fully-typed codebase (e.g. `disallow_untyped_defs`, `warn_unused_ignores`); third-party libs without stubs (fastmcp) may need `ignore_missing_imports` overrides
- Add `ruff` and `mypy` to the `dev` optional-dependency group

Fix findings in code, not by blanket-disabling rules. Per-line `# noqa`/`# type: ignore` with a reason is acceptable where a rule genuinely misfires (existing intentional `noqa: BLE001` comments must survive).

## Context

Brief item 7: "No enforced lint/type gate. Add ruff + mypy config and run in CI. Code is clean but contributors expect the gate." Ideate Challenger flagged that a never-gated codebase will surface real findings (e.g. untyped `client=None` httpx params, `os._Environ` annotation in `server.py:163`) — fixing them is in scope for this REQ; the CI wiring is REQ-018.

## Acceptance Criteria

- [x] `pyproject.toml` contains `[tool.ruff]`/`[tool.ruff.lint]` and `[tool.mypy]` sections, and `dev` extras include `ruff` and `mypy`
- [x] `ruff check .` exits 0 with zero findings
- [x] `mypy src` exits 0 with zero errors
- [x] `pytest` remains green — no behaviour change from lint/type fixes

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** In a venv with `pip install -e '.[dev]'`: `ruff check .`
   - Expected: exit 0, "All checks passed"
2. **test** `mypy src`
   - Expected: exit 0, "Success: no issues found"
3. **test** `pytest`
   - Expected: full suite green (handoff: lint/type refactors → unchanged runtime behaviour)

## Outputs

- pyproject.toml — Added `[tool.ruff]`/`[tool.ruff.lint]` (E,F,W,I,UP,B; line-length 100; target py310) and `[tool.mypy]` (python 3.10, disallow_untyped_defs, warn_unused_ignores, `ignore_missing_imports` for `fastmcp.*`); added `ruff`/`mypy` to dev extras.
- src/dns_verify_mcp/resolver.py — Fixed lint/type findings in code (import ordering, PEP 604 unions, type annotations, None-narrowing); behaviour-preserving.
- src/dns_verify_mcp/server.py — raise-from (B904), batch-warming None-narrowing, `http_asgi_app` return annotation, TYPE_CHECKING httpx import; behaviour-preserving.
- tests/test_resolver.py — E501 line wraps + import ordering.
- tests/test_server.py — E501 line wrap.
