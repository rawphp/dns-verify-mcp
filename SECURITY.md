# Security Policy

## Passive-only boundary

`dns-verify-mcp` performs **passive DNS resolution only** — it reads public
DNS records (MX, A/AAAA, TXT) via an injected resolver and nothing else. It
never sends mail, opens SMTP connections, probes hosts, attempts zone
transfers, or calls any third-party data broker / paid enrichment API. See
the README's ["What it does NOT do"](README.md#what-it-does-not-do) section
and the module docstring in `src/dns_verify_mcp/resolver.py` for the same
boundary in the codebase's own words. This invariant is enforced by
`tests/test_docs.py::test_functional_code_is_grep_clean_of_banned_behaviour`,
which fails the build if banned markers (`smtplib`, `socket`, `RCPT TO`,
`shodan`, `nmap`, `masscan`, `axfr`) ever appear in functional source.

Because the server only ever resolves DNS records for a caller-supplied name,
its main attack surface is a caller pointing it at a name that resolves
somewhere it shouldn't (internal/private infrastructure). The resolved-IP
guard (`unsafe_resolution` / `resolves_to_private`) exists specifically to
surface — not silently follow — resolutions to private, loopback,
link-local, or otherwise reserved IP ranges, including via an MX exchange
host (`mx_resolves_to_private`).

## HTTP transport hardening

The default transport is **stdio** (the MCP client launches the server as a
local subprocess) — there is no network exposure in this mode.

The optional HTTP transport (`--http` / `DNS_VERIFY_HTTP=1`) is intended for
a network-isolated agent that cannot use stdio, and comes with hard
expectations:

- **A bearer token is required.** The server refuses to start in HTTP mode
  without `DNS_VERIFY_TOKEN` set.
- **Never expose it as a public endpoint.** It must sit behind a private
  tunnel (Tailscale, Cloudflare Tunnel, or equivalent) and/or a firewall that
  restricts inbound access to trusted hosts only.
- **Do not bind `0.0.0.0`** without a tunnel in front of it. The default bind
  address is `127.0.0.1` for a reason.

If you operate an HTTP deployment and believe your token or tunnel
configuration may have been exposed, rotate `DNS_VERIFY_TOKEN` immediately and
treat the deployment as compromised until you've confirmed no unauthorized
requests were served.

### Bearer token comparison

HTTP-mode auth is `fastmcp.server.auth.providers.jwt.StaticTokenVerifier`
(`fastmcp==3.4.2`, pinned by `fastmcp>=3.4,<4`), wired in
`apply_http_auth` (`src/dns_verify_mcp/server.py`). Its `verify_token`
compares the presented token with a **dict-key lookup** —
`token_data = self.tokens.get(token)` — not a plain `==` string
comparison. A dict lookup hashes the full input via CPython's
SipHash-based `str.__hash__`, which is seeded per-process from
`PYTHONHASHSEED` (randomized by default). This defeats the classic
byte-at-a-time timing attack that targets naive `==`/early-exit string
comparisons, because an attacker cannot use partial-match timing to infer
the correct token one byte at a time — the hash (and therefore the
lookup's timing profile) does not vary predictably with how many leading
bytes of a guess are correct. **Conclusion: safe as-is** — no
`secrets.compare_digest` wrapper was added; this note documents the
verification for future reviewers rather than a mitigation applied in
this package.

## Supported versions

Only the latest published release on PyPI receives security fixes. There is
no long-term-support branch at this stage of the project.

## Reporting a vulnerability

Please report suspected vulnerabilities privately rather than opening a
public issue:

- **Preferred:** [GitHub Security Advisories](https://github.com/rawphp/dns-verify-mcp/security/advisories/new)
  on `rawphp/dns-verify-mcp`.
- **Alternative:** email tomkaczocha@gmail.com.

Please include a description of the issue, reproduction steps, and the
affected version. We'll acknowledge reports as promptly as we can and credit
reporters in the fix's changelog entry unless you'd prefer otherwise.
