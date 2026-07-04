# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-07-04

Initial public release.

### Added

- `resolve_mx` and `resolve_mx_batch` MCP tools: passive DNS verification of a
  domain's ability to receive mail (MX / A / AAAA / TXT resolution), returning
  a structured JSON result with a single `verdict` field to branch on.
- Verdicts: `mail_ok`, `null_mx`, `no_mail`, `dead_domain`, `unsafe_resolution`,
  `error`.
- Stable machine `reason` codes for every verdict, including
  `mx_resolves_to_private` — an MX exchange host (not just the domain itself)
  resolving to a private/loopback/link-local/reserved IP.
- `aaaa` field in the result schema, surfacing IPv6 addresses gathered during
  resolution (previously used only internally by the resolved-IP guard).
- stdio transport (default, subprocess launch by the MCP client) and an
  authenticated streamable-HTTP transport (`--http`) for network-isolated
  agents, gated by a required bearer token (`DNS_VERIFY_TOKEN`).
- Two resolver backends: the system resolver (UDP/53) and DNS-over-HTTPS
  (`DNS_VERIFY_RESOLVER=doh`) for hosts where UDP/53 is blocked.
- In-memory TTL cache (`DNS_VERIFY_CACHE_TTL`, default 300s) keyed by
  normalised domain, shared across `resolve_mx_batch` calls to dedupe repeat
  lookups.
- Reserved-name and reserved/disallowed-IP guards so `localhost`, reserved
  TLD/SLDs, and internal-looking resolutions are surfaced as `skipped` or
  `unsafe_resolution` rather than treated as reachable.

[0.1.0]: https://github.com/rawphp/dns-verify-mcp/releases/tag/v0.1.0
