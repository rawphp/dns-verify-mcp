# REQ-029: Path — public repo cutover (clean history, GitHub, PyPI, listings)

<!-- claimed-start -->
**Claimed by:** Toms-MacBook-Pro.local.99061
**Claimed at:** 2026-07-04T00:41:23Z
**Heartbeat:** 2026-07-04T00:41:23Z
<!-- claimed-end -->

**UR:** UR-003
**Status:** in-progress
**Created:** 2026-07-04
**Layer:** none
**Entry point:** A visitor opens https://github.com/rawphp/dns-verify-mcp or runs `pip install dns-verify-mcp`
**Terminal state:** A fresh public GitHub repo exists with a single clean initial commit containing only public files (no .do-work/, no BUILD_PROMPT.md, no private business context), CI is green on 3.10–3.13, v0.1.0 is live on PyPI via trusted publishing, and MCP registry / awesome-mcp listings are submitted
**Parent:**
**Closure proof:**
**Criteria approved:** agent-drafted
**Priority:** 1
**Size:** M
**Files:** .gitignore
**Depends on:** REQ-014, REQ-015, REQ-016, REQ-017, REQ-018, REQ-019, REQ-020, REQ-023, REQ-026, REQ-027, REQ-028

## Task

Final path-unit closing brief items 1, 2, and 13. Worker-executable scope:

- Add `.do-work/` to `.gitignore` so PM state never enters the public history
- Run the privacy grep gate over every file that will ship (everything except `.do-work/` and `.git/`): `grep -rniE 'hubspot|outreach|playbook|blitzm|BUILD_PROMPT|bounced' --exclude-dir=.do-work --exclude-dir=.git .` and confirm zero hits in shippable files (the README's generic use of "cold-email outreach" as a use-case description is acceptable ONLY if the user has not asked otherwise — flag any judgment-call hits in the report rather than deciding silently)
- Confirm `git ls-files` after gitignore contains no `BUILD_PROMPT.md` (already deleted from disk by the user on 2026-07-04)

The actual history reset, GitHub repo creation, PyPI publisher configuration, tagging, and listings are human actions — see Post-merge validation.

## Context

Brief items 1–2 + 13, updated by mid-capture reality: on 2026-07-04 the user already deleted BUILD_PROMPT.md, re-inited the local git history, and emptied/deleted the GitHub repo — but the current local history still contains `.do-work/` commits (the root commit is UR-003 PM state), so a final clean init commit is still required before the public push. Clarified: the cutover is human-gated (delete/recreate repo, option 3 in UR-003 clarifications); trusted publishing = push tag v0.1.0.

## Acceptance Criteria

- [ ] `.gitignore` contains a `.do-work/` line
- [ ] Privacy grep gate passes: zero private-context hits in shippable files, with any judgment-call matches (e.g. the README use-case sentence) explicitly listed in the worker report
- [ ] `pytest`, `ruff check .`, and `mypy src` all green at cutover point (the tree that will become the public initial commit is verified)

## Verification Steps

> Execute these after implementation to confirm the feature actually works at runtime. Each must pass before committing.

1. **runtime** `grep -n "^\.do-work/$" .gitignore`
   - Expected: one match
2. **runtime** `grep -rniE 'hubspot|playbook|blitzm|BUILD_PROMPT' --exclude-dir=.do-work --exclude-dir=.git . || echo clean`
   - Expected: prints `clean` (zero hits outside .do-work)
3. **test** In a venv with `pip install -e '.[dev]'`: `pytest && ruff check . && mypy src`
   - Expected: all three gates green (handoff: final tree → public-ready state)

## Post-merge validation

- [ ] Action: craft the clean public history — from this repo: `git checkout --orphan release && git rm -r --cached . && git add -A && git commit -m "dns-verify-mcp v0.1.0 — passive DNS verification MCP server" && git branch -M release main` — Observable outcome: `git log --oneline | wc -l` prints 1 and `git ls-files | grep -cE '^\.do-work|BUILD_PROMPT'` prints 0
- [ ] Action: create the fresh public GitHub repo `rawphp/dns-verify-mcp` (`gh repo create rawphp/dns-verify-mcp --public --source . --push` or via web UI, then `git push -u origin main`) — Observable outcome: the repo page shows a single initial commit, LICENSE badge "MIT", and no .do-work/ or BUILD_PROMPT.md anywhere
- [ ] Action: watch the first Actions run — Observable outcome: CI green on all four Python versions (3.10–3.13) plus the lint job
- [ ] Action: configure PyPI Trusted Publishing — on pypi.org, add a pending publisher for project `dns-verify-mcp`: owner `rawphp`, repo `dns-verify-mcp`, workflow `release.yml`, environment `pypi` — Observable outcome: pypi.org shows the pending publisher entry
- [ ] Action: `git tag v0.1.0 && git push origin v0.1.0` — Observable outcome: release workflow green; https://pypi.org/project/dns-verify-mcp/ live with authors, project URLs, README render, and classifiers
- [ ] Action: submit listings — PR to the official MCP servers registry (modelcontextprotocol/servers community list) and to an awesome-mcp-servers list — Observable outcome: both PRs open and linked in the closure report
