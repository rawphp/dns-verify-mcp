---
ur: UR-003
received: 2026-07-04
status: captured
classification: feature
layers_in_scope: [core, server]
layer_decisions: {}
reqs:
  - { id: REQ-014, layer: none, integration_confidence: n/a }
  - { id: REQ-015, layer: none, integration_confidence: n/a }
  - { id: REQ-016, layer: none, integration_confidence: n/a }
  - { id: REQ-017, layer: none, integration_confidence: n/a }
  - { id: REQ-018, layer: none, integration_confidence: n/a }
  - { id: REQ-019, layer: none, integration_confidence: n/a }
  - { id: REQ-020, layer: none, integration_confidence: n/a }
  - { id: REQ-021, layer: core, integration_confidence: high }
  - { id: REQ-022, layer: server, integration_confidence: high }
  - { id: REQ-023, layer: none, integration_confidence: n/a }
  - { id: REQ-024, layer: core, integration_confidence: high }
  - { id: REQ-025, layer: server, integration_confidence: high }
  - { id: REQ-026, layer: none, integration_confidence: n/a }
  - { id: REQ-027, layer: server, integration_confidence: high }
  - { id: REQ-028, layer: none, integration_confidence: n/a }
  - { id: REQ-029, layer: none, integration_confidence: n/a }
acknowledged_partials: []
---

<!-- capture-summary-start -->
## Capture summary (2026-07-04)

| Item | Value |
|---|---|
| Classification | feature |
| Layers in scope | core, server |
| Layer decisions | (none — all covered) |
| REQs generated | 16 |

| REQ | Layer | Integration confidence |
|---|---|---|
| REQ-014 | none | n/a |
| REQ-015 | none | n/a |
| REQ-016 | none | n/a |
| REQ-017 | none | n/a |
| REQ-018 | none | n/a |
| REQ-019 | none | n/a |
| REQ-020 | none | n/a |
| REQ-021 | core | high |
| REQ-022 | server | high |
| REQ-023 | none | n/a |
| REQ-024 | core | high |
| REQ-025 | server | high |
| REQ-026 | none | n/a |
| REQ-027 | server | high |
| REQ-028 | none | n/a |
| REQ-029 | none | n/a |

Note (2026-07-04, capture): mid-capture the user manually re-inited the local git history, deleted BUILD_PROMPT.md, and emptied the GitHub repo — brief items 1–2 are partially pre-completed; the remaining cutover (clean init commit, fresh public repo, PyPI, listings) is scoped to REQ-029.
<!-- capture-summary-end -->

# UR-003: User Request

## Request

let's get this project OSS ready

Blocking (must fix before publishing)

1. Private business context is tracked and would ship. BUILD_PROMPT.md contains "HubSpot CRM", "6 of 27 real sends bounced", "the outreach system" — your business. And the entire .do-work/ folder (UR-001/002 briefs, decisions.md, playbook references) is internal PM state about your outreach operation. Extract into a fresh standalone repo that excludes .do-work/ and drops/rewrites BUILD_PROMPT.md.
2. Fresh git history. Current commits reference .do-work/archive/REQ-*, UR-002, the outreach-system branch, your playbook. A public repo shouldn't carry that trail — re-init with clean history.
3. No LICENSE file. pyproject declares MIT but the file doesn't exist (PyPI + GitHub both want it). Also migrate pyproject to SPDX license = "MIT" — the { text = "MIT" } form is deprecated in current packaging.

Polish (credibility)

4. pyproject metadata is bare — no authors, no [project.urls] (Homepage/Repository/Issues), no readme =, no keywords/classifiers. This is exactly what people see on PyPI.
5. No CI. A GitHub Actions matrix running pytest on 3.10–3.13. For a tool that claims >=3.10, prove it across the range (you verified 3.10 manually once; CI makes it permanent).
6. Missing CHANGELOG.md, CONTRIBUTING.md, SECURITY.md — the SECURITY file should reiterate the "passive DNS only, never connects" boundary and how to report.
7. No enforced lint/type gate. Add ruff + mypy config and run in CI. Code is clean but contributors expect the gate.
8. py.typed marker missing — you have full type hints but no marker, so downstream consumers can't see them. One empty file, real payoff.
9. Example domain is a real company. README/schema use blitzm.com (it live-resolves to mail_ok). Swap for a neutral placeholder. (Wryly, you can't use example.com anymore — your own reserved-set guard skips it now.)

Would genuinely make it better

10. Surface IPv6 in output. The a field is IPv4-only; AAAA is used internally for the guard but never returned. Add an aaaa field — users doing their own analysis will want it.
11. The MX-exchange guard gap I flagged last turn: unsafe_resolution checks the domain's A/AAAA, not where its MX host resolves. A mail_ok domain whose MX points internal still slips through — the real hardening for untrusted input.
12. Verify the bearer compare is constant-time. Confirm FastMCP's StaticTokenVerifier doesn't use a plain == (timing side-channel). Minor behind a tunnel, but security reviewers will look — worth a one-line note either way.
13. Distribution is what makes an MCP server useful — publish to PyPI and list it in the MCP server registry / awesome-mcp. A DNS-verify MCP is broadly reusable beyond outreach.

## Clarifications

**Q:** What author/owner identity goes into pyproject `authors` and `[project.urls]`?
**A:** Tom Kaczocha <tomkaczocha@gmail.com>; GitHub owner `rawphp` (repo `rawphp/dns-verify-mcp`) *(inferred, confirmed)*

**Q:** Is the package name `dns-verify-mcp` available on PyPI and should we keep it?
**A:** Yes — pypi.org returns 404 for it (name free); keep it *(inferred, confirmed)*

**Q:** What is the full footprint of the blitzm.com swap (item 9)?
**A:** README.md + tests/test_resolver.py only; test_docs.py does not pin the example domain *(inferred, confirmed)*

**Q:** The brief says "extract into a fresh standalone repo" (items 1–2) — but this repo's history contains the entire old cowork workspace (xero-copilot, forge-inspect commits…) and that history is already pushed to the private rawphp/dns-verify-mcp on GitHub. How should the public repo come to be?
**A:** Delete the GitHub repo and create a fresh one in place: do all content work here first, then a final REQ builds a single clean initial commit (orphan branch, .do-work gitignored and untracked, BUILD_PROMPT.md gone) as the new main; the GitHub repo is deleted and recreated fresh (human-gated) so no dirty history lingers in GitHub's caches. This directory remains the one working copy. Note: after the reset, .do-work stays on disk but is untracked — do-work metadata commits become no-ops from then on.

**Q:** Item 11 (MX-exchange guard): which exchanges get checked, and does an exchange-triggered hit carry a distinct reason code?
**A:** Check every MX exchange host's A/AAAA (MX sets are small; cache absorbs repeats). Exchange-triggered hits keep verdict `unsafe_resolution` + `resolves_to_private: true` but get a distinct reason `mx_resolves_to_private`. Transient exchange-lookup failures are swallowed (advisory) — they never downgrade a verdict.

**Q:** Item 13: how should the PyPI publish happen?
**A:** Trusted publishing via CI — a GitHub Actions release workflow using PyPI Trusted Publishing (OIDC, no stored token). Configuring the trusted publisher on pypi.org is a one-time human step; after that, publishing = pushing a version tag. Registry / awesome-mcp listings are external PRs, gated as human post-merge checks.

**Q:** Item 9: what replaces blitzm.com in the README schema example and tests?
**A:** gmail.com — universally recognised, obviously illustrative, actually resolves with MX so a copy-paste of the README example live-reproduces `mail_ok`. Tests use it with fake resolvers anyway.
