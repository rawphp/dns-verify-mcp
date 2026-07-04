"""FastMCP server exposing the passive DNS-verification tools.

This module wraps the pure logic in :mod:`dns_verify_mcp.resolver` — it adds NO
DNS logic of its own. Transport is **stdio by default** (the client launches
this as a subprocess); an optional authenticated HTTP mode is added in a later
REQ.

CRITICAL: stdout carries the MCP protocol on stdio. Nothing may be printed to
stdout — all logging goes to stderr.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import sys
from typing import Any

from fastmcp import FastMCP

from . import resolver

# Overall per-call cap for resolve_mx_batch so an oversized list cannot exhaust
# the host. Excess items are dropped deterministically (first N kept) with a
# logged warning — never silently.
_BATCH_MAX_ITEMS = 500

logger = logging.getLogger("dns_verify_mcp")

# Built once from the environment at import time. Tests monkeypatch these.
_config = resolver.config_from_env()
_resolver_fn, _resolver_label = resolver.make_resolver_fn(_config)
_cache = resolver.TTLCache(_config.cache_ttl)

app = FastMCP("dns-verify")


def resolve_mx(input: str) -> dict:  # noqa: A002 - `input` matches the documented schema
    """Passive DNS check. Returns whether a domain can receive email (has MX
    records) and whether it resolves at all. Accepts an email address, a bare
    domain, or a URL. Does NOT send mail, open SMTP connections, or probe hosts.

    Branch on the single ``verdict`` field:

    - ``mail_ok``            — >=1 usable (non-null) MX record; the domain can
      receive mail (the domain half of a send gate passes).
    - ``null_mx``            — RFC 7505 null MX (``0 .``); the domain explicitly
      refuses mail. Do not send.
    - ``no_mail``            — the domain resolves (A/AAAA) but publishes no MX.
      Treat as a bounce risk; do not send.
    - ``dead_domain``        — NXDOMAIN; the domain does not exist in DNS. Strong
      signal the lead is dead.
    - ``unsafe_resolution``  — the domain resolves to a private / loopback /
      link-local / reserved IP (e.g. ``10.0.0.5``, ``169.254.169.254``), OR one
      of its MX exchange hosts does. Looks internal / split-horizon, not a real
      external mail target. Do not send; flag as internal/suspicious. The
      ``resolves_to_private`` boolean is true.
    - ``error``              — timeout / SERVFAIL / malformed or skipped input.
      Treat as UNVERIFIED: retry or check manually. NOT a pass and NOT a fail.

    Every result also carries a machine ``reason`` code (``has_usable_mx``,
    ``null_mx``, ``no_mx``, ``nxdomain``, ``resolves_to_private``,
    ``mx_resolves_to_private``, ``reserved_name``, ``invalid_input``,
    ``timeout``, ``servfail``) so you can branch on cause without parsing the
    free-text ``error``/``notes``.

    MX proves the domain accepts mail, not that a specific mailbox exists — a
    named-contact / non-generic-local-part check remains the caller's job.
    """
    return resolver.check(
        input, _resolver_fn, resolver_label=_resolver_label, cache=_cache
    )


app.tool(resolve_mx)


async def resolve_mx_batch(items: list[str], concurrency: int = 10) -> list[dict]:
    """Passive DNS check for many inputs at once. Returns a list of the same
    result objects as ``resolve_mx`` (one per input, in input order), resolved
    concurrently up to ``concurrency`` at a time. Duplicate domains are queried
    once and served from a shared cache. Does NOT send mail or probe hosts.

    Inputs beyond an internal per-call cap are dropped (a warning is logged); the
    returned list then contains only the processed items.
    """
    total = list(items)
    if len(total) > _BATCH_MAX_ITEMS:
        logger.warning(
            "resolve_mx_batch: %d items exceeds cap %d; processing first %d only",
            len(total),
            _BATCH_MAX_ITEMS,
            _BATCH_MAX_ITEMS,
        )
        total = total[:_BATCH_MAX_ITEMS]

    if not total:
        return []

    bound = max(1, min(concurrency, len(total)))
    semaphore = asyncio.Semaphore(bound)

    async def resolve_one(raw: str) -> dict:
        async with semaphore:
            try:
                return await asyncio.to_thread(
                    resolver.check, raw, _resolver_fn, _resolver_label, None, _cache
                )
            except Exception as exc:  # noqa: BLE001 - one bad item must not sink the batch
                logger.warning("resolve_mx_batch: item %r failed: %s", raw, exc)
                # Build via _base_result — the single source of truth for the
                # result-dict shape — so this fallback never drifts from a
                # normal result's key set (aaaa, reason, resolves_to_private).
                fallback = resolver._base_result(None, _resolver_label, resolver._utc_now_iso())
                fallback["input"] = raw
                fallback["error"] = str(exc)
                fallback["notes"] = resolver._NOTE_UNVERIFIED
                return fallback

    # Warm the shared cache once per unique resolvable domain so concurrent
    # duplicates resolve to a single backend query. Skipped only when no cache
    # is configured (nothing to warm).
    if _cache is not None:
        seen: set[str] = set()
        unique_raws: list[str] = []
        for raw in total:
            normalised = resolver.normalise(raw)
            if normalised.domain is not None and normalised.domain not in seen:
                seen.add(normalised.domain)
                unique_raws.append(raw)
        if unique_raws:
            await asyncio.gather(*(resolve_one(r) for r in unique_raws))

    # Assemble results in input order; duplicates now hit the warm cache.
    return list(await asyncio.gather(*(resolve_one(r) for r in total)))


app.tool(resolve_mx_batch)


def configure_logging() -> None:
    """Route all logging to STDERR so stdout stays a clean MCP channel."""
    root = logging.getLogger()
    has_stderr_handler = any(
        isinstance(h, logging.StreamHandler) and getattr(h, "stream", None) is sys.stderr
        for h in root.handlers
    )
    if not has_stderr_handler:
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        root.addHandler(handler)
    root.setLevel(logging.INFO)


def _http_enabled(cli_http: bool, env: os._Environ | dict) -> bool:
    if cli_http:
        return True
    return env.get("DNS_VERIFY_HTTP", "").strip().lower() in ("1", "true", "yes", "on")


def apply_http_auth(token: str | None) -> None:
    """Attach static bearer-token auth to the app for HTTP mode.

    Raises ``ValueError`` when no token is set — the server must never bind an
    unauthenticated HTTP listener. The token is read from env only and is never
    logged.
    """
    if not token:
        raise ValueError(
            "DNS_VERIFY_TOKEN is required for HTTP mode — refusing to start an "
            "unauthenticated listener. Set DNS_VERIFY_TOKEN and put the endpoint "
            "behind a private tunnel (Tailscale / Cloudflare Tunnel); never expose "
            "it as an open public endpoint."
        )
    from fastmcp.server.auth.providers.jwt import StaticTokenVerifier

    app.auth = StaticTokenVerifier({token: {"client_id": "dns-verify-client", "scopes": []}})


def http_asgi_app(path: str | None = None) -> Any:
    """Return the Starlette ASGI app for HTTP mode (used by tests and ASGI hosts)."""
    return app.http_app(path=path)


def main(argv: list[str] | None = None) -> None:
    """Entry point. stdio by default; ``--http`` (or ``DNS_VERIFY_HTTP=1``) serves
    authenticated streamable-HTTP. Banner is suppressed and all logs go to stderr
    so stdout stays a clean MCP channel on stdio."""
    parser = argparse.ArgumentParser(
        prog="dns-verify-mcp",
        description="Passive DNS verification MCP server (resolve_mx bounce gate).",
    )
    parser.add_argument(
        "--http",
        action="store_true",
        help="serve over authenticated streamable-HTTP instead of stdio",
    )
    parser.add_argument(
        "--host", default=os.environ.get("DNS_VERIFY_HOST", "127.0.0.1")
    )
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("DNS_VERIFY_PORT", "8080"))
    )
    args = parser.parse_args(argv)

    configure_logging()

    if _http_enabled(args.http, os.environ):
        try:
            apply_http_auth(os.environ.get("DNS_VERIFY_TOKEN"))
        except ValueError as exc:
            logger.error("%s", exc)
            print(f"error: {exc}", file=sys.stderr)
            raise SystemExit(1) from exc
        logger.info(
            "dns-verify-mcp starting on http://%s:%s (resolver=%s, bearer auth ON)",
            args.host,
            args.port,
            _resolver_label,
        )
        app.run(transport="http", host=args.host, port=args.port, show_banner=False)
    else:
        logger.info("dns-verify-mcp starting on stdio (resolver=%s)", _resolver_label)
        app.run(transport="stdio", show_banner=False)


if __name__ == "__main__":
    main()
