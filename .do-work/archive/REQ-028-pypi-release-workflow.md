# REQ-028: PyPI trusted-publishing release workflow

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** none
**Entry point:**
**Terminal state:**
**Parent:**
**Closure proof:** checkpoint_log:passed commit:7408b01
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** .github/workflows/release.yml
**Depends on:**

## Task

Add `.github/workflows/release.yml` implementing PyPI Trusted Publishing (OIDC, no stored token):

- Trigger: push of tags matching `v*`
- Build job: checkout, set up Python, `python -m build` (sdist + wheel), upload artifacts
- Publish job: `pypa/gh-action-pypi-publish` with `permissions: id-token: write` and an `environment: pypi` block — no password/token secrets anywhere

## Context

Brief item 13 + clarification: "Trusted publishing via CI — publishing = pushing a version tag; configuring the trusted publisher on pypi.org is a one-time human step" (that human step lives in REQ-029's post-merge checklist). Package name `dns-verify-mcp` confirmed free on PyPI.

## Acceptance Criteria

- [x] `.github/workflows/release.yml` exists, is valid YAML, triggers on `v*` tags, builds sdist+wheel with `python -m build`, and publishes via `pypa/gh-action-pypi-publish`
- [x] The publish job declares `id-token: write` permission and references no secret token
- [x] A local `python -m build` of the package succeeds (proves the workflow's build step will work)

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `python3 -c "import yaml; d=yaml.safe_load(open('.github/workflows/release.yml')); s=str(d); assert 'gh-action-pypi-publish' in s and 'id-token' in s"` (install pyyaml in the venv if absent)
   - Expected: exits 0 — workflow parses with OIDC publish
2. **build** In a scratch venv: `pip install build && python -m build` (handoff: pyproject metadata → distributable artifacts)
   - Expected: sdist and wheel produced in dist/ without errors
3. **test** `pytest`
   - Expected: full suite green

## Outputs

- .github/workflows/release.yml — GitHub Actions release workflow triggered on `v*` tags: build job (checkout, setup-python, `python -m build` sdist+wheel, upload-artifact) + publish job (download-artifact, `pypa/gh-action-pypi-publish@release/v1`) with `permissions: id-token: write` and `environment: pypi`. PyPI Trusted Publishing (OIDC) — no stored token/secret anywhere.
