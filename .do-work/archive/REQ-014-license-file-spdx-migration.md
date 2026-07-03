# REQ-014: Add LICENSE file and migrate pyproject to SPDX license

**UR:** UR-003
**Status:** done
**Created:** 2026-07-04
**Layer:** none
**Entry point:**
**Terminal state:**
**Parent:**
**Closure proof:** checkpoint_log:passed commit:c0aa90c
**Criteria approved:** agent-drafted
**Priority:** 2
**Size:** S
**Files:** LICENSE, pyproject.toml
**Depends on:**

## Task

Create a `LICENSE` file at the repo root containing the standard MIT license text with the copyright line `Copyright (c) 2026 Tom Kaczocha`. Migrate `pyproject.toml` from the deprecated `license = { text = "MIT" }` table form to the SPDX string form `license = "MIT"`.

## Context

Brief item 3: "No LICENSE file. pyproject declares MIT but the file doesn't exist (PyPI + GitHub both want it). Also migrate pyproject to SPDX `license = "MIT"` — the `{ text = "MIT" }` form is deprecated in current packaging." Confirmed identity (clarifications): Tom Kaczocha <tomkaczocha@gmail.com>.

## Acceptance Criteria

- [x] `LICENSE` exists at the repo root with the full standard MIT license text and the line `Copyright (c) 2026 Tom Kaczocha`
- [x] `pyproject.toml` contains `license = "MIT"` (SPDX string) and no `license = { text = ... }` table form remains
- [x] The package still installs: `pip install -e .` succeeds with the migrated metadata

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **test** `python3 -c "import tomllib; d=tomllib.load(open('pyproject.toml','rb')); assert d['project']['license']=='MIT', d['project']['license']"`
   - Expected: exits 0 — license is the SPDX string `"MIT"`
2. **runtime** `grep -c "MIT License" LICENSE && grep -c "Copyright (c) 2026 Tom Kaczocha" LICENSE`
   - Expected: both greps return ≥1 — LICENSE file has the MIT text and correct copyright line
3. **runtime** Create a scratch venv and run `pip install -e .` (handoff: pyproject metadata → pip metadata parse)
   - Expected: install succeeds with no metadata warnings about the license field
4. **test** `pytest`
   - Expected: full suite green (no regression)

## Outputs

- LICENSE — Standard full MIT license text with copyright line `Copyright (c) 2026 Tom Kaczocha`.
- pyproject.toml — Migrated `license` from the deprecated `{ text = "MIT" }` table to the SPDX string `license = "MIT"`.
