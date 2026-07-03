# REQ-015: Complete pyproject metadata (authors, urls, readme, keywords, classifiers)

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** none
**Entry point:**
**Terminal state:**
**Parent:**
**Closure proof:** checkpoint_log:passed commit:5bb65d2
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** pyproject.toml
**Depends on:**

## Task

Fill out the bare `[project]` metadata in `pyproject.toml`:

- `authors = [{ name = "Tom Kaczocha", email = "tomkaczocha@gmail.com" }]`
- `readme = "README.md"`
- `keywords` — e.g. `["mcp", "model-context-protocol", "dns", "mx", "email-verification", "deliverability", "bounce"]`
- `classifiers` — Development Status, Intended Audience, Programming Language :: Python :: 3.10 / 3.11 / 3.12 / 3.13, Topic :: Internet :: Name Service (DNS), Typing :: Typed. Do NOT add a `License ::` classifier (deprecated in favour of the SPDX `license` field).
- `[project.urls]` — Homepage / Repository / Issues pointing at `https://github.com/rawphp/dns-verify-mcp`

## Context

Brief item 4: "pyproject metadata is bare — no authors, no [project.urls], no readme =, no keywords/classifiers. This is exactly what people see on PyPI." Identity and GitHub owner confirmed in UR-003 clarifications (owner `rawphp`, package name `dns-verify-mcp` is free on PyPI). REQ-014 touches the same file (license field) — footprint overlap will serialize the two; no hard dependency.

## Acceptance Criteria

- [x] `pyproject.toml` `[project]` contains `authors` (Tom Kaczocha / tomkaczocha@gmail.com), `readme = "README.md"`, non-empty `keywords`, and classifiers covering Python 3.10–3.13 and `Typing :: Typed`
- [x] `[project.urls]` has Homepage, Repository, and Issues entries all under `https://github.com/rawphp/dns-verify-mcp`
- [x] No `License ::` classifier is present
- [x] `pip install -e .` succeeds with the new metadata

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `python3 -c "import tomllib; p=tomllib.load(open('pyproject.toml','rb'))['project']; assert p['authors'][0]['email']=='tomkaczocha@gmail.com'; assert p['readme']=='README.md'; assert p['keywords']; assert any('3.13' in c for c in p['classifiers']); assert not any(c.startswith('License ::') for c in p['classifiers']); assert 'rawphp/dns-verify-mcp' in p['urls']['Repository']"`
   - Expected: exits 0 — all metadata fields present and correct
2. **runtime** In a scratch venv, `pip install -e .` (handoff: pyproject → installed dist metadata)
   - Expected: install succeeds; `pip show dns-verify-mcp` shows author and home-page/project-URL fields populated
3. **test** `pytest`
   - Expected: full suite green

## Outputs

- pyproject.toml — Completed `[project]` metadata: `authors` (Tom Kaczocha <tomkaczocha@gmail.com>), `readme = "README.md"`, `keywords`, `classifiers` (Dev Status 4-Beta, Intended Audience, Python 3.10–3.13, Topic :: Internet :: Name Service (DNS), Typing :: Typed — no `License ::` classifier), and `[project.urls]` Homepage/Repository/Issues under https://github.com/rawphp/dns-verify-mcp. REQ-014's SPDX `license = "MIT"` preserved.
