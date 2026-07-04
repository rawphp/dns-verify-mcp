# dns-verify-mcp

A small, production-quality **MCP (Model Context Protocol) server** that performs
**passive DNS verification** as a pre-send "bounce gate" for cold-email outreach.
Before an email is drafted or sent, an automated workflow calls the `resolve_mx`
tool to confirm a prospect's domain is real and can receive mail (publishes MX
records) — catching dead domains and no-mail domains that would otherwise bounce
and damage sender reputation. The consumer is another AI agent, so every result is
structured JSON with a single `verdict` field to branch on.

## What it does NOT do

This tool performs **passive DNS resolution only** — it reads public DNS records
(MX, A/AAAA, TXT) and nothing else. It does **NOT**:

- send email, open any SMTP connection, or do `RCPT TO` mailbox probing;
- port-scan, WAF-fingerprint, or otherwise actively probe target hosts;
- attempt DNS zone transfers (AXFR), Shodan queries, Google dorking, or scraping;
- call any third-party data broker, "email verification" SaaS, or paid API;
- emit any telemetry or analytics.

MX proves a domain **accepts mail**, not that a specific mailbox exists — the
named-contact / non-generic-local-part check (e.g. rejecting a bare `info@`) is a
**separate gate the caller still owns**.

## Verdict reference

Branch on the single `verdict` field:

| verdict | meaning | caller / CRM action |
|---|---|---|
| `mail_ok` | ≥1 usable (non-null) MX record; domain can receive mail | domain half of the send gate passes |
| `null_mx` | RFC 7505 null MX (`0 .`) — domain explicitly refuses mail | do not send; push to enrichment queue |
| `no_mail` | domain resolves (A/AAAA) but publishes no MX | do not send (bounce risk); push to enrichment queue |
| `dead_domain` | NXDOMAIN — domain does not exist in DNS | strong dead-lead signal; flag / move to Lost |
| `unsafe_resolution` | domain (or one of its MX exchange hosts) resolves to a private/loopback/link-local/reserved IP (e.g. `10.0.0.5`, `169.254.169.254`) — looks internal / split-horizon | do not send; flag as internal/suspicious (`resolves_to_private: true`) |
| `error` | timeout, SERVFAIL, or malformed/skipped input | **unverified** — retry or check manually; NOT a pass and NOT a fail |

### Reason codes

Every result also carries a stable machine `reason` code so a caller can branch on cause without parsing the free-text `error`/`notes`:

| reason | when |
|---|---|
| `has_usable_mx` | verdict `mail_ok` |
| `null_mx` | verdict `null_mx` |
| `no_mx` | verdict `no_mail` |
| `nxdomain` | verdict `dead_domain` |
| `resolves_to_private` | verdict `unsafe_resolution` |
| `mx_resolves_to_private` | verdict `unsafe_resolution` triggered by an MX exchange host resolving to a disallowed IP |
| `reserved_name` | skipped: `localhost`, reserved TLD/SLD, single-label name |
| `invalid_input` | skipped: IP literal, empty, or malformed input |
| `timeout` | error: the DNS query timed out |
| `servfail` | error: SERVFAIL / no reachable nameservers |

## Result schema

```json
{
  "input": "info@gmail.com",
  "domain": "gmail.com",
  "verdict": "mail_ok",
  "resolves": true,
  "has_mx": true,
  "null_mx": false,
  "mx": [{"priority": 10, "exchange": "gmail-smtp-in.l.google.com"}],
  "a": ["142.250.0.0"],
  "aaaa": ["2607:f8b0:4023:c06::1a"],
  "spf_present": true,
  "resolves_to_private": false,
  "reason": "has_usable_mx",
  "resolver": "system",
  "checked_at": "2026-07-04T09:12:00Z",
  "error": null,
  "notes": "Domain publishes 1 MX host; can receive mail. MX proves the domain accepts mail, not that a specific mailbox exists."
}
```

`resolve_mx` accepts an email address, a bare domain, or a URL. `resolve_mx_batch(items, concurrency=10)` returns a list of the same result objects, concurrency-limited, deduping shared domains via a cache.

## Requirements

- Python **3.10+**.
- **Outbound DNS**: UDP/53 to the system resolver (default), **or** DoH over
  outbound 443 for hosts where UDP/53 is blocked (`DNS_VERIFY_RESOLVER=doh`).

## Install

```bash
# with uv (recommended)
uv venv
uv pip install -e .

# or with pip
python -m venv .venv && . .venv/bin/activate
pip install -e .
```

## Run

**stdio (default)** — the MCP client launches the server as a subprocess:

```bash
dns-verify-mcp
# or
python -m dns_verify_mcp.server
```

**HTTP (production topology)** — serve authenticated streamable-HTTP on a
networked host so a network-isolated agent can reach it. A bearer token is
**required**; the server refuses to start without one:

```bash
DNS_VERIFY_TOKEN=$(openssl rand -hex 32) dns-verify-mcp --http --host 127.0.0.1 --port 8080
```

> ⚠️ The HTTP endpoint must sit behind auth **and** a private tunnel
> (Tailscale, Cloudflare Tunnel) — **never** an open public endpoint. The
> default host is `127.0.0.1`; do not bind `0.0.0.0` without a tunnel in front.

## MCP client registration (stdio)

Add to your Claude Desktop / Claude Code config (`claude_desktop_config.json`).
See [`examples/claude_desktop_config.json`](examples/claude_desktop_config.json):

```json
{
  "mcpServers": {
    "dns-verify": {
      "command": "/absolute/path/to/dns-verify-mcp/.venv/bin/dns-verify-mcp",
      "args": []
    }
  }
}
```

## Configuration (environment variables)

| Variable | Default | Purpose |
|---|---|---|
| `DNS_VERIFY_TIMEOUT` | `3.0` | per-query timeout (seconds) |
| `DNS_VERIFY_CACHE_TTL` | `300` | in-memory cache TTL (seconds), keyed by normalised domain |
| `DNS_VERIFY_RESOLVER` | `system` | `system` (UDP/53) or `doh` (HTTPS 443) |
| `DNS_VERIFY_DOH_URL` | `https://dns.google/resolve` | DoH JSON endpoint |
| `DNS_VERIFY_HTTP` | _(unset)_ | `1` to enable HTTP transport (same as `--http`) |
| `DNS_VERIFY_TOKEN` | _(unset)_ | bearer token; **required** for HTTP mode |
| `DNS_VERIFY_HOST` / `DNS_VERIFY_PORT` | `127.0.0.1` / `8080` | HTTP bind address |

## Development

```bash
uv pip install -e '.[dev]'
pytest              # offline unit tests
pytest --live       # also run live DNS smoke tests (needs network)
```

## License

MIT.
