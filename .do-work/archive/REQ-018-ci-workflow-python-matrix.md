# REQ-018: GitHub Actions CI — pytest matrix 3.10–3.13 + lint/type jobs

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** none
**Entry point:**
**Terminal state:**
**Parent:**
**Closure proof:** checkpoint_log:passed commit:01bbc9f
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** .github/workflows/ci.yml, README.md
**Depends on:** REQ-017

## Task

Add `.github/workflows/ci.yml` running on push and pull_request:

- a `test` job with a Python matrix `["3.10", "3.11", "3.12", "3.13"]` that installs `.[dev]` and runs `pytest` (offline tests only — do not pass `--live`)
- a `lint` job running `ruff check .` and `mypy src` (configs from REQ-017)

Also fix the stale README line: "Requirements — Python **3.11+**" must become **3.10+** to match `requires-python = ">=3.10"` (relaxed in UR-002, see decisions.md).

## Context

Brief item 5: "No CI. A GitHub Actions matrix running pytest on 3.10–3.13. For a tool that claims >=3.10, prove it across the range." Ideate flagged the README/pyproject contradiction — CI would otherwise 'prove' a range the README denies. Actual green runs on GitHub are only observable after the public-repo cutover (REQ-029 post-merge checklist).

## Acceptance Criteria

- [x] `.github/workflows/ci.yml` exists, is valid YAML, and defines a pytest job with matrix entries for exactly 3.10, 3.11, 3.12, 3.13
- [x] The workflow runs `ruff check .` and `mypy src` (either in the matrix job or a separate lint job)
- [x] README Requirements section says Python 3.10+ (no remaining "3.11+" claim)
- [x] `pytest` green locally

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `python3 -c "import yaml,sys; d=yaml.safe_load(open('.github/workflows/ci.yml')); vers=str(d); assert all(v in vers for v in ['3.10','3.11','3.12','3.13'])"` (install pyyaml in the venv if absent)
   - Expected: exits 0 — workflow parses and covers all four versions
2. **runtime** `grep -n "3.11+" README.md; grep -n "3.10" README.md`
   - Expected: no `3.11+` match remains; Requirements cites 3.10+
3. **test** `pytest`
   - Expected: full suite green

## Outputs

- .github/workflows/ci.yml — GitHub Actions workflow on push/PR: `test` job (matrix 3.10/3.11/3.12/3.13, uv-provisioned, offline `pytest -q`, no `--live`) + `lint` job (`ruff check .`, `mypy src`).
- README.md — Corrected Requirements line from Python 3.11+ to 3.10+ to match `requires-python >=3.10`.
