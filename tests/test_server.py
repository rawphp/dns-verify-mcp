"""Tests for the FastMCP server layer (resolve_mx tool + stdio transport)."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

from dns_verify_mcp import resolver, server

_PROJECT_ROOT = Path(__file__).resolve().parent.parent

_DOCUMENTED_KEYS = {
    "input", "domain", "verdict", "resolves", "has_mx", "null_mx", "mx", "a",
    "aaaa", "spf_present", "resolves_to_private", "reason", "resolver", "checked_at",
    "error", "notes",
}


class FakeResolver:
    def __init__(self, responses: dict) -> None:
        self.responses = responses
        self.calls: list[tuple[str, str]] = []

    def __call__(self, name: str, rdtype: str):
        self.calls.append((name, rdtype))
        r = self.responses.get(rdtype, resolver.NoAnswer)
        if isinstance(r, type) and issubclass(r, Exception):
            raise r()
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture
def mail_ok_backend(monkeypatch):
    fake = FakeResolver({"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"]})
    monkeypatch.setattr(server, "_resolver_fn", fake)
    monkeypatch.setattr(server, "_resolver_label", "system")
    monkeypatch.setattr(server, "_cache", None)
    return fake


def test_resolve_mx_returns_full_documented_schema(mail_ok_backend) -> None:
    result = server.resolve_mx("info@a.io")
    assert set(result.keys()) == _DOCUMENTED_KEYS
    assert result["verdict"] == "mail_ok"
    assert result["domain"] == "a.io"
    assert result["input"] == "info@a.io"


def test_docstring_states_passive_and_does_not_send() -> None:
    doc = server.resolve_mx.__doc__ or ""
    assert "Passive DNS check" in doc
    assert "Does NOT send mail" in doc
    assert "mailbox exists" in doc  # states MX != mailbox


def test_docstring_documents_unsafe_resolution_and_reason() -> None:
    doc = server.resolve_mx.__doc__ or ""
    assert "unsafe_resolution" in doc
    assert "resolves_to_private" in doc
    assert "reason" in doc


def test_unsafe_resolution_surfaces_through_tool(monkeypatch) -> None:
    fake = FakeResolver({"MX": [(10, "mx.acme.com.")], "A": ["10.0.0.5"]})
    monkeypatch.setattr(server, "_resolver_fn", fake)
    monkeypatch.setattr(server, "_resolver_label", "system")
    monkeypatch.setattr(server, "_cache", None)

    async def run():
        async with Client(server.app) as client:
            res = await client.call_tool("resolve_mx", {"input": "user@internal.acme.com"})
            return res

    res = asyncio.run(run())
    data = getattr(res, "data", None) or getattr(res, "structured_content", None)
    assert data["verdict"] == "unsafe_resolution"
    assert data["resolves_to_private"] is True
    assert data["reason"] == "resolves_to_private"


def test_mx_exchange_private_surfaces_through_tool(monkeypatch) -> None:
    # Domain's own A is public; its MX exchange resolves to a private IP.
    # The exchange guard (REQ-024) must trip through the actual server tool
    # surface, not just resolver.check() directly — closes REQ-023's path.
    def backend(name: str, rdtype: str):
        if name == "acme.com":
            if rdtype == "MX":
                return [(10, "mx.acme.com.")]
            if rdtype == "A":
                return ["142.250.0.14"]
            raise resolver.NoAnswer()
        if name == "mx.acme.com" and rdtype == "A":
            return ["10.0.0.5"]
        raise resolver.NoAnswer()

    monkeypatch.setattr(server, "_resolver_fn", backend)
    monkeypatch.setattr(server, "_resolver_label", "system")
    monkeypatch.setattr(server, "_cache", None)

    async def run():
        async with Client(server.app) as client:
            res = await client.call_tool("resolve_mx", {"input": "user@acme.com"})
            return res

    res = asyncio.run(run())
    data = getattr(res, "data", None) or getattr(res, "structured_content", None)
    assert data["verdict"] == "unsafe_resolution"
    assert data["resolves_to_private"] is True
    assert data["reason"] == "mx_resolves_to_private"
    assert "mx.acme.com" in data["notes"]


def test_env_config_defaults_and_doh_selection() -> None:
    assert resolver.config_from_env({}).resolver == "system"
    assert resolver.config_from_env({"DNS_VERIFY_RESOLVER": "doh"}).resolver == "doh"


def test_in_memory_tools_list_and_call(mail_ok_backend) -> None:
    async def run():
        async with Client(server.app) as client:
            tools = await client.list_tools()
            names = [t.name for t in tools]
            assert "resolve_mx" in names
            res = await client.call_tool("resolve_mx", {"input": "info@a.io"})
            return res

    res = asyncio.run(run())
    data = getattr(res, "data", None) or getattr(res, "structured_content", None)
    assert data["verdict"] == "mail_ok"


def test_stdio_handshake_is_clean_and_lists_resolve_mx() -> None:
    # A successful stdio MCP handshake proves stdout carries ONLY protocol frames
    # (banner suppressed, logs on stderr). Any stray stdout print would corrupt
    # the stream and this would fail. No tool call → no network.
    transport = StdioTransport(
        command=sys.executable,
        args=["-m", "dns_verify_mcp.server"],
        cwd=str(_PROJECT_ROOT),
    )

    async def run():
        async with Client(transport) as client:
            tools = await client.list_tools()
            return [t.name for t in tools]

    names = asyncio.run(run())
    assert "resolve_mx" in names


# --------------------------------------------------------------------------
# resolve_mx_batch (REQ-006)
# --------------------------------------------------------------------------

import threading  # noqa: E402
import time  # noqa: E402


class ConcurrencyProbe:
    """Backend that tracks peak concurrent in-flight lookups."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.current = 0
        self.peak = 0
        self.calls: list[tuple[str, str]] = []

    def __call__(self, name: str, rdtype: str):
        with self._lock:
            self.calls.append((name, rdtype))
            self.current += 1
            self.peak = max(self.peak, self.current)
        try:
            time.sleep(0.02)
            if rdtype == "MX":
                return [(10, f"mx.{name}.")]
            if rdtype == "A":
                return ["1.2.3.4"]
            raise resolver.NoAnswer()
        finally:
            with self._lock:
                self.current -= 1


def test_batch_returns_aligned_results(monkeypatch) -> None:
    fake = FakeResolver({"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"]})
    monkeypatch.setattr(server, "_resolver_fn", fake)
    monkeypatch.setattr(server, "_resolver_label", "system")
    monkeypatch.setattr(server, "_cache", resolver.TTLCache(300))
    res = asyncio.run(server.resolve_mx_batch(["a.io", "info@a.io"], concurrency=2))
    assert len(res) == 2
    assert res[0]["input"] == "a.io" and res[1]["input"] == "info@a.io"
    assert all(r["verdict"] == "mail_ok" for r in res)


def test_batch_respects_concurrency_bound(monkeypatch) -> None:
    probe = ConcurrencyProbe()
    monkeypatch.setattr(server, "_resolver_fn", probe)
    monkeypatch.setattr(server, "_resolver_label", "system")
    monkeypatch.setattr(server, "_cache", resolver.TTLCache(300))
    items = [f"d{i}.io" for i in range(6)]
    asyncio.run(server.resolve_mx_batch(items, concurrency=2))
    assert probe.peak <= 2
    assert probe.peak >= 1


def test_batch_dedupes_shared_domain_via_cache(monkeypatch) -> None:
    fake = FakeResolver({"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"]})
    monkeypatch.setattr(server, "_resolver_fn", fake)
    monkeypatch.setattr(server, "_resolver_label", "system")
    monkeypatch.setattr(server, "_cache", resolver.TTLCache(300))
    res = asyncio.run(
        server.resolve_mx_batch(["info@a.io", "a.io", "hello@a.io"], concurrency=3)
    )
    assert len(res) == 3
    assert all(r["verdict"] == "mail_ok" for r in res)
    # One shared domain -> a single MX query despite three inputs.
    assert [c[1] for c in fake.calls].count("MX") == 1


def test_batch_isolates_per_item_errors(monkeypatch) -> None:
    def backend(name: str, rdtype: str):
        if name.startswith("bad"):
            raise resolver.Timeout()
        if rdtype == "MX":
            return [(10, f"mx.{name}.")]
        if rdtype == "A":
            return ["1.2.3.4"]
        raise resolver.NoAnswer()

    monkeypatch.setattr(server, "_resolver_fn", backend)
    monkeypatch.setattr(server, "_resolver_label", "system")
    monkeypatch.setattr(server, "_cache", resolver.TTLCache(300))
    res = asyncio.run(
        server.resolve_mx_batch(["good-a.io", "bad-x.io", "good-b.io"], concurrency=3)
    )
    assert [r["verdict"] for r in res] == ["mail_ok", "error", "mail_ok"]


def test_batch_fallback_dict_matches_normal_result_schema(monkeypatch) -> None:
    # Force the outer `except` branch in resolve_mx_batch's per-item worker by
    # making resolver.check itself raise (distinct from a DNS-layer error like
    # Timeout/NoAnswer, which resolver.check already handles internally).
    monkeypatch.setattr(server, "_resolver_label", "system")
    monkeypatch.setattr(server, "_cache", None)

    def raising_check(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(resolver, "check", raising_check)

    res = asyncio.run(server.resolve_mx_batch(["bad.io"], concurrency=1))

    assert len(res) == 1
    item = res[0]
    # Fallback semantics unchanged.
    assert item["verdict"] == "error"
    assert item["error"] == "boom"
    assert item["input"] == "bad.io"
    # Full schema parity with a normal result (including aaaa, reason,
    # resolves_to_private) — a batch consumer must never KeyError on a
    # failed item.
    assert set(item.keys()) == _DOCUMENTED_KEYS


def test_batch_enforces_overall_cap(monkeypatch) -> None:
    fake = FakeResolver(
        {"MX": resolver.NoAnswer, "A": resolver.NoAnswer, "AAAA": resolver.NoAnswer}
    )
    monkeypatch.setattr(server, "_resolver_fn", fake)
    monkeypatch.setattr(server, "_resolver_label", "system")
    monkeypatch.setattr(server, "_cache", None)
    items = [f"d{i}.io" for i in range(server._BATCH_MAX_ITEMS + 5)]
    res = asyncio.run(server.resolve_mx_batch(items, concurrency=8))
    assert len(res) == server._BATCH_MAX_ITEMS


# --------------------------------------------------------------------------
# HTTP transport + bearer auth (REQ-007)
# --------------------------------------------------------------------------

import httpx  # noqa: E402

_MCP_INIT = {
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
        "protocolVersion": "2025-06-18",
        "capabilities": {},
        "clientInfo": {"name": "t", "version": "1"},
    },
}
_MCP_HDR = {"content-type": "application/json", "accept": "application/json, text/event-stream"}


@pytest.fixture
def restore_auth():
    original = server.app.auth
    try:
        yield
    finally:
        server.app.auth = original


def test_http_mode_fails_fast_without_token(monkeypatch) -> None:
    monkeypatch.delenv("DNS_VERIFY_TOKEN", raising=False)
    monkeypatch.delenv("DNS_VERIFY_HTTP", raising=False)
    with pytest.raises(SystemExit) as exc:
        server.main(["--http"])
    assert exc.value.code == 1


def test_apply_http_auth_requires_token(restore_auth) -> None:
    with pytest.raises(ValueError):
        server.apply_http_auth(None)
    with pytest.raises(ValueError):
        server.apply_http_auth("")


def test_static_verifier_accepts_only_configured_token(restore_auth) -> None:
    server.apply_http_auth("SECRET")

    async def run():
        good = await server.app.auth.verify_token("SECRET")
        bad = await server.app.auth.verify_token("WRONG")
        return good, bad

    good, bad = asyncio.run(run())
    assert good is not None
    assert bad is None


def test_http_endpoint_401_without_token_200_with(restore_auth) -> None:
    server.apply_http_auth("TESTTOKEN")
    asgi = server.http_asgi_app()

    async def run():
        async with asgi.router.lifespan_context(asgi):
            transport = httpx.ASGITransport(app=asgi)
            async with httpx.AsyncClient(
                transport=transport, base_url="http://test", follow_redirects=True
            ) as client:
                no_auth = await client.post("/mcp/", json=_MCP_INIT, headers=_MCP_HDR)
                wrong = await client.post(
                    "/mcp/", json=_MCP_INIT, headers={**_MCP_HDR, "Authorization": "Bearer WRONG"}
                )
                valid = await client.post(
                    "/mcp/",
                    json=_MCP_INIT,
                    headers={**_MCP_HDR, "Authorization": "Bearer TESTTOKEN"},
                )
                return no_auth.status_code, wrong.status_code, valid.status_code

    no_auth, wrong, valid = asyncio.run(run())
    assert no_auth == 401
    assert wrong == 401
    assert valid == 200


def test_bearer_token_is_never_logged() -> None:
    from pathlib import Path

    src = Path(server.__file__).read_text()
    for line in src.splitlines():
        stripped = line.strip()
        if stripped.startswith(("logger.", "print(")):
            assert "token" not in stripped.lower(), f"token referenced in log/print: {line}"
