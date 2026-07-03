"""Unit tests for dns_verify_mcp.resolver — all offline (mocked resolver_fn)."""

from __future__ import annotations

import pytest

from dns_verify_mcp import resolver

# --------------------------------------------------------------------------
# Input normalisation & reserved-name guard (REQ-002)
# --------------------------------------------------------------------------


class TestNormalise:
    def test_url_with_userinfo_scheme_and_case(self) -> None:
        n = resolver.normalise("HTTPS://Info@Blitzm.COM/")
        assert not n.skipped
        assert n.domain == "blitzm.com"

    def test_bare_domain_unchanged(self) -> None:
        n = resolver.normalise("blitzm.com")
        assert not n.skipped
        assert n.domain == "blitzm.com"

    def test_email_last_at_lowercase_trailing_dot(self) -> None:
        n = resolver.normalise("user@sub.EXAMPLE-corp.io.")
        assert not n.skipped
        assert n.domain == "sub.example-corp.io"

    def test_surrounding_whitespace_stripped(self) -> None:
        n = resolver.normalise("   blitzm.com \t")
        assert not n.skipped
        assert n.domain == "blitzm.com"

    def test_idn_converted_to_punycode(self) -> None:
        n = resolver.normalise("münchen.de")
        assert not n.skipped
        assert n.domain == "xn--mnchen-3ya.de"

    @pytest.mark.parametrize(
        "raw",
        [
            "1.2.3.4",
            "[::1]",
            "::1",
            "localhost",
            "foo.local",
            "foo.test",
            "foo.example",
            "foo.invalid",
            "svc.internal",
            "intranet",  # single-label bare name
        ],
    )
    def test_reserved_and_ip_literals_are_skipped(self, raw: str) -> None:
        n = resolver.normalise(raw)  # must not raise
        assert n.skipped
        assert n.skip_reason

    def test_ipv6_literal_via_userinfo_skipped_before_idna(self) -> None:
        # The IP/reserved check must run on the raw host BEFORE IDNA encoding,
        # so an IPv6 literal reached through an email local-part is a clean skip.
        n = resolver.normalise("bob@[::1]")
        assert n.skipped
        assert n.skip_reason

    def test_empty_input_skipped(self) -> None:
        n = resolver.normalise("")
        assert n.skipped

    def test_garbage_input_never_raises(self) -> None:
        for raw in ["!!!", "  ", "http://", "@", "a b c.com", "x" * 300]:
            n = resolver.normalise(raw)  # must not raise for any string
            assert n.skipped or n.domain


# --------------------------------------------------------------------------
# Expanded reserved set + disallowed-IP helper (REQ-009)
# --------------------------------------------------------------------------


class TestExpandedReservedSet:
    @pytest.mark.parametrize(
        "raw",
        [
            "foo.onion",
            "foo.alt",
            "1.2.3.4.in-addr.arpa",
            "b.a.9.8.ip6.arpa",
            "example.com",
            "example.net",
            "example.org",
            "sub.example.com",  # subdomains of reserved SLD also skip
        ],
    )
    def test_expanded_reserved_names_skip(self, raw: str) -> None:
        n = resolver.normalise(raw)
        assert n.skipped
        assert n.skip_reason

    @pytest.mark.parametrize("raw", ["example.io", "notexample.com", "google.com"])
    def test_non_reserved_lookalikes_resolve(self, raw: str) -> None:
        n = resolver.normalise(raw)
        assert not n.skipped
        assert n.domain == raw

    def test_public_ip_literal_still_skipped_on_input(self) -> None:
        # Input side skips ALL IP literals (public or private) — you can't email an IP.
        assert resolver.normalise("1.2.3.4").skipped
        assert resolver.normalise("[::1]").skipped
        assert resolver.normalise("8.8.8.8").skipped


class TestIsDisallowedIP:
    @pytest.mark.parametrize(
        "ip",
        [
            "10.0.0.5",
            "127.0.0.1",
            "169.254.169.254",  # cloud metadata
            "::1",
            "fc00::1",  # IPv6 ULA
            "::ffff:10.0.0.5",  # IPv4-mapped IPv6
            "0.0.0.0",
            "100.64.0.1",  # CGNAT
            "224.0.0.1",  # multicast
        ],
    )
    def test_disallowed_addresses(self, ip: str) -> None:
        assert resolver._is_disallowed_ip(ip) is True

    @pytest.mark.parametrize("ip", ["142.250.0.14", "8.8.8.8", "1.1.1.1", "2607:f8b0::200e"])
    def test_public_addresses_allowed(self, ip: str) -> None:
        assert resolver._is_disallowed_ip(ip) is False

    def test_malformed_ip_returns_false_no_raise(self) -> None:
        assert resolver._is_disallowed_ip("not-an-ip") is False
        assert resolver._is_disallowed_ip("") is False


# --------------------------------------------------------------------------
# Verdict decision tree (REQ-003)
# --------------------------------------------------------------------------

from datetime import datetime, timezone  # noqa: E402

_FIXED_NOW = datetime(2026, 7, 4, 9, 12, 0, tzinfo=timezone.utc)

_DOCUMENTED_KEYS = {
    "input",
    "domain",
    "verdict",
    "resolves",
    "has_mx",
    "null_mx",
    "mx",
    "a",
    "aaaa",
    "spf_present",
    "resolves_to_private",
    "reason",
    "resolver",
    "checked_at",
    "error",
    "notes",
}


class FakeResolver:
    """Deterministic, offline resolver_fn.

    ``responses`` maps an rdtype ("MX"/"A"/"AAAA"/"TXT") to either a list of
    records or an exception (class or instance) to raise. A missing rdtype
    defaults to raising NoAnswer (the name exists, no record of that type).

    ``by_name`` optionally overrides ``responses`` for specific queried names
    (e.g. an MX exchange host distinct from the domain itself) — maps a name
    to its own rdtype->response dict, checked before falling back to
    ``responses``. Needed to give a domain's own A/AAAA a different answer
    than its MX exchange's A/AAAA in the same fake.
    """

    def __init__(self, responses: dict, by_name: dict | None = None) -> None:
        self.responses = responses
        self.by_name = by_name or {}
        self.calls: list[tuple[str, str]] = []

    def __call__(self, name: str, rdtype: str):
        self.calls.append((name, rdtype))
        overrides = self.by_name.get(name)
        if overrides is not None and rdtype in overrides:
            r = overrides[rdtype]
        else:
            r = self.responses.get(rdtype, resolver.NoAnswer)
        if isinstance(r, type) and issubclass(r, Exception):
            raise r()
        if isinstance(r, Exception):
            raise r
        return r


class TestVerdicts:
    def test_mail_ok(self) -> None:
        fake = FakeResolver(
            {
                "MX": [(10, "aspmx.l.google.com.")],
                "A": ["142.250.0.0"],
                "AAAA": ["2607:f8b0::1"],
                "TXT": ["v=spf1 include:_spf.google.com ~all"],
            }
        )
        r = resolver.check("info@blitzm.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "mail_ok"
        assert r["has_mx"] is True
        assert r["null_mx"] is False
        assert r["resolves"] is True
        assert r["mx"] == [{"priority": 10, "exchange": "aspmx.l.google.com"}]
        assert r["a"] == ["142.250.0.0"]
        assert r["aaaa"] == ["2607:f8b0::1"]
        assert r["spf_present"] is True
        assert r["input"] == "info@blitzm.com"
        assert r["domain"] == "blitzm.com"
        assert r["checked_at"] == "2026-07-04T09:12:00Z"
        assert r["error"] is None
        assert r["reason"] == "has_usable_mx"
        assert r["resolves_to_private"] is False

    def test_null_mx_survives_trailing_dot_normalisation(self) -> None:
        # A single "0 ." record is the RFC 7505 null MX. Stripping the trailing
        # dot must NOT erase the signal.
        fake = FakeResolver({"MX": [(0, ".")], "A": ["1.2.3.4"]})
        r = resolver.check("blitzm.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "null_mx"
        assert r["null_mx"] is True
        assert r["has_mx"] is False

    def test_no_mail_when_a_resolves_but_no_mx(self) -> None:
        fake = FakeResolver({"MX": resolver.NoAnswer, "A": ["1.2.3.4"]})
        r = resolver.check("blitzm.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "no_mail"
        assert r["has_mx"] is False
        assert r["resolves"] is True
        assert "5321" in r["notes"]

    def test_dead_domain_on_nxdomain(self) -> None:
        fake = FakeResolver({"MX": resolver.NXDomain})
        r = resolver.check("nonexistent-xyz.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "dead_domain"
        assert r["resolves"] is False
        assert r["has_mx"] is False

    def test_error_on_timeout_returns_dict_not_raise(self) -> None:
        fake = FakeResolver({"MX": resolver.Timeout})
        r = resolver.check("blitzm.com", fake, now=_FIXED_NOW)
        assert isinstance(r, dict)
        assert r["verdict"] == "error"
        assert r["error"]

    def test_skipped_input_maps_to_error(self) -> None:
        fake = FakeResolver({"MX": [(10, "mx.example-corp.io.")]})
        r = resolver.check("bob@[::1]", fake, now=_FIXED_NOW)
        assert r["verdict"] == "error"
        assert r["error"]
        assert fake.calls == []  # never queried a skipped input

    def test_mx_sorted_ascending_and_normalised(self) -> None:
        fake = FakeResolver(
            {
                "MX": [
                    (20, "B.MX.test-corp.io."),
                    (10, "a.mx.test-corp.io."),
                    (30, "c.mx.test-corp.io."),
                ],
                "A": ["1.2.3.4"],
            }
        )
        r = resolver.check("test-corp.io", fake, now=_FIXED_NOW)
        assert [m["priority"] for m in r["mx"]] == [10, 20, 30]
        assert r["mx"][1]["exchange"] == "b.mx.test-corp.io"  # lowercased, no trailing dot

    def test_spf_absent_and_txt_failure_does_not_change_verdict(self) -> None:
        fake = FakeResolver(
            {"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"], "TXT": resolver.Timeout}
        )
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "mail_ok"  # SPF is advisory
        assert r["spf_present"] is False

    def test_all_documented_keys_present(self) -> None:
        fake = FakeResolver({"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"]})
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert set(r.keys()) == _DOCUMENTED_KEYS

    def test_resolver_label_reflected(self) -> None:
        fake = FakeResolver({"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"]})
        r = resolver.check("a.io", fake, resolver_label="doh", now=_FIXED_NOW)
        assert r["resolver"] == "doh"


# --------------------------------------------------------------------------
# Resolver backends & TTL cache (REQ-004)
# --------------------------------------------------------------------------

import httpx  # noqa: E402


def _doh_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


class TestBackendSelection:
    def test_default_is_system(self) -> None:
        cfg = resolver.config_from_env({})
        fn, label = resolver.make_resolver_fn(cfg)
        assert label == "system"

    def test_doh_selected_by_env(self) -> None:
        cfg = resolver.config_from_env(
            {"DNS_VERIFY_RESOLVER": "doh", "DNS_VERIFY_DOH_URL": "https://dns.google/resolve"}
        )
        assert cfg.resolver == "doh"
        fn, label = resolver.make_resolver_fn(cfg)
        assert label == "doh"

    def test_config_defaults(self) -> None:
        cfg = resolver.config_from_env({})
        assert cfg.timeout == 3.0
        assert cfg.cache_ttl == 300
        assert cfg.resolver == "system"


class TestDoHBackend:
    def test_status0_mx_drives_mail_ok(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            rdtype = request.url.params.get("type")
            if rdtype == "MX":
                return httpx.Response(
                    200,
                    json={"Status": 0, "Answer": [{"type": 15, "data": "10 aspmx.l.google.com."}]},
                )
            if rdtype == "A":
                return httpx.Response(
                    200,
                    json={"Status": 0, "Answer": [{"type": 1, "data": "142.250.0.0"}]},
                )
            return httpx.Response(200, json={"Status": 0, "Answer": []})

        client = _doh_client(handler)

        def fn(name: str, rdtype: str):
            return resolver.doh_resolver_fn(
                name, rdtype, url="https://dns.google/resolve", client=client
            )

        r = resolver.check("blitzm.com", fn, resolver_label="doh", now=_FIXED_NOW)
        assert r["verdict"] == "mail_ok"
        assert r["mx"] == [{"priority": 10, "exchange": "aspmx.l.google.com"}]

    def test_status3_drives_dead_domain(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"Status": 3})

        client = _doh_client(handler)

        def fn(name: str, rdtype: str):
            return resolver.doh_resolver_fn(
                name, rdtype, url="https://dns.google/resolve", client=client
            )

        r = resolver.check("nonexistent-xyz.com", fn, resolver_label="doh", now=_FIXED_NOW)
        assert r["verdict"] == "dead_domain"

    def test_http_error_is_timeout(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(503)

        client = _doh_client(handler)
        with pytest.raises(resolver.Timeout):
            resolver.doh_resolver_fn("blitzm.com", "MX", url="https://x/resolve", client=client)


class _FakeClock:
    def __init__(self, t: float = 0.0) -> None:
        self.t = t

    def __call__(self) -> float:
        return self.t


class TestTTLCache:
    def test_hit_does_not_requery(self) -> None:
        fake = FakeResolver({"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"]})
        cache = resolver.TTLCache(ttl_seconds=300, clock=_FakeClock(0.0))
        r1 = resolver.check("info@a.io", fake, now=_FIXED_NOW, cache=cache)
        r2 = resolver.check("a.io", fake, now=_FIXED_NOW, cache=cache)
        assert r1["verdict"] == r2["verdict"] == "mail_ok"
        # Two distinct raw inputs, same normalised domain -> backend queried once.
        assert [c[1] for c in fake.calls].count("MX") == 1
        assert r2["input"] == "a.io"  # cached copy still reflects the caller's input

    def test_expiry_triggers_requery(self) -> None:
        clock = _FakeClock(0.0)
        fake = FakeResolver({"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"]})
        cache = resolver.TTLCache(ttl_seconds=300, clock=clock)
        resolver.check("a.io", fake, now=_FIXED_NOW, cache=cache)
        clock.t = 301.0  # advance past TTL
        resolver.check("a.io", fake, now=_FIXED_NOW, cache=cache)
        assert [c[1] for c in fake.calls].count("MX") == 2

    def test_error_not_cached(self) -> None:
        fake = FakeResolver({"MX": resolver.Timeout})
        cache = resolver.TTLCache(ttl_seconds=300, clock=_FakeClock(0.0))
        resolver.check("a.io", fake, now=_FIXED_NOW, cache=cache)
        assert len(cache) == 0


# --------------------------------------------------------------------------
# Live smoke tests (REQ-004) — skipped unless --live
# --------------------------------------------------------------------------


@pytest.mark.live
class TestLiveSmoke:
    def _system_fn(self):
        fn, _ = resolver.make_resolver_fn(resolver.Config())
        return fn

    def test_google_hosted_domain_is_mail_ok(self) -> None:
        r = resolver.check("google.com", self._system_fn())
        assert r["verdict"] == "mail_ok"
        assert r["has_mx"] is True

    def test_random_nonexistent_domain_is_dead(self) -> None:
        r = resolver.check("nonexistent-zzz-9q7x2k4m1p8w.com", self._system_fn())
        assert r["verdict"] == "dead_domain"


# --------------------------------------------------------------------------
# Resolved-IP guard (unsafe_resolution) + reason field (REQ-010)
# --------------------------------------------------------------------------


class TestResolvedIPGuard:
    def test_private_a_overrides_mail_ok(self) -> None:
        fake = FakeResolver({"MX": [(10, "mx.acme.com.")], "A": ["10.0.0.5"]})
        r = resolver.check("user@internal.acme.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "unsafe_resolution"
        assert r["resolves_to_private"] is True
        assert r["reason"] == "resolves_to_private"

    def test_metadata_ip_overrides_no_mail(self) -> None:
        fake = FakeResolver({"MX": resolver.NoAnswer, "A": ["169.254.169.254"]})
        r = resolver.check("metadata.example-corp.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "unsafe_resolution"
        assert r["resolves_to_private"] is True

    def test_dual_public_and_private_triggers_any(self) -> None:
        fake = FakeResolver(
            {"MX": [(10, "mx.a.io.")], "A": ["142.250.0.14", "10.0.0.5"]}
        )
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "unsafe_resolution"  # ANY disallowed IP triggers

    def test_disallowed_aaaa_triggers_even_without_a(self) -> None:
        # Proves AAAA is now inspected (previously discarded).
        fake = FakeResolver(
            {"MX": [(10, "mx.a.io.")], "A": resolver.NoAnswer, "AAAA": ["fc00::1"]}
        )
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "unsafe_resolution"
        assert r["resolves_to_private"] is True

    def test_public_resolution_unchanged(self) -> None:
        fake = FakeResolver({"MX": [(10, "mx.a.io.")], "A": ["142.250.0.14"]})
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "mail_ok"
        assert r["resolves_to_private"] is False
        assert r["reason"] == "has_usable_mx"


class TestMXExchangeGuard:
    def test_mx_exchange_resolves_to_private_ip_trips_guard(self) -> None:
        # Domain's own A is public; its MX exchange resolves to a private IP.
        fake = FakeResolver(
            {"MX": [(10, "mx.acme.com.")], "A": ["142.250.0.14"]},
            by_name={"mx.acme.com": {"A": ["10.0.0.5"]}},
        )
        r = resolver.check("acme.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "unsafe_resolution"
        assert r["resolves_to_private"] is True
        assert r["reason"] == "mx_resolves_to_private"
        assert "mx.acme.com" in r["notes"]
        assert "10.0.0.5" in r["notes"]

    def test_mx_exchange_lookup_timeout_is_swallowed(self) -> None:
        # A transient failure resolving the exchange never downgrades the
        # verdict — mirrors _gather_addresses' advisory rule.
        fake = FakeResolver(
            {"MX": [(10, "mx.acme.com.")], "A": ["142.250.0.14"]},
            by_name={"mx.acme.com": {"A": resolver.Timeout}},
        )
        r = resolver.check("acme.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "mail_ok"
        assert r["resolves_to_private"] is False
        assert r["reason"] == "has_usable_mx"

    def test_domain_own_ip_private_wins_over_mx_guard(self) -> None:
        # Domain guard runs first and wins: reason stays resolves_to_private,
        # and the exchange is never even queried (guard short-circuits).
        fake = FakeResolver({"MX": [(10, "mx.acme.com.")], "A": ["10.0.0.5"]})
        r = resolver.check("acme.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "unsafe_resolution"
        assert r["reason"] == "resolves_to_private"
        assert ("mx.acme.com", "A") not in fake.calls

    def test_mx_exchange_guard_trips_on_backup_exchange(self) -> None:
        # Multiple exchanges; only the higher-priority-number backup is
        # poisoned. The guard must still trip.
        fake = FakeResolver(
            {"MX": [(10, "primary.acme.com."), (20, "backup.acme.com.")], "A": ["142.250.0.14"]},
            by_name={
                "primary.acme.com": {"A": ["1.2.3.4"]},
                "backup.acme.com": {"A": ["192.168.1.5"]},
            },
        )
        r = resolver.check("acme.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "unsafe_resolution"
        assert r["reason"] == "mx_resolves_to_private"
        assert "backup.acme.com" in r["notes"]


class TestReasonPerVerdict:
    def test_reason_codes_map_to_verdicts(self) -> None:
        cases = [
            (
                FakeResolver({"MX": [(10, "mx.a.io.")], "A": ["1.1.1.1"]}),
                "mail_ok",
                "has_usable_mx",
            ),
            (FakeResolver({"MX": [(0, ".")], "A": ["1.1.1.1"]}), "null_mx", "null_mx"),
            (FakeResolver({"MX": resolver.NoAnswer, "A": ["1.1.1.1"]}), "no_mail", "no_mx"),
            (FakeResolver({"MX": resolver.NXDomain}), "dead_domain", "nxdomain"),
            (FakeResolver({"MX": resolver.Timeout}), "error", "timeout"),
            (FakeResolver({"MX": resolver.ServFail}), "error", "servfail"),
        ]
        for fake, verdict, reason in cases:
            r = resolver.check("a.io", fake, now=_FIXED_NOW)
            assert r["verdict"] == verdict, (verdict, r["verdict"])
            assert r["reason"] == reason, (reason, r["reason"])

    def test_skipped_reserved_input_reason(self) -> None:
        r = resolver.check("foo.onion", FakeResolver({}), now=_FIXED_NOW)
        assert r["verdict"] == "error"
        assert r["reason"] == "reserved_name"

    def test_skipped_invalid_input_reason(self) -> None:
        r = resolver.check("1.2.3.4", FakeResolver({}), now=_FIXED_NOW)
        assert r["verdict"] == "error"
        assert r["reason"] == "invalid_input"


# --------------------------------------------------------------------------
# aaaa field surfaced in output (REQ-021)
# --------------------------------------------------------------------------


class TestAAAAField:
    def test_aaaa_populated_on_mail_ok(self) -> None:
        fake = FakeResolver(
            {"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"], "AAAA": ["2607:f8b0::1"]}
        )
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "mail_ok"
        assert r["aaaa"] == ["2607:f8b0::1"]

    def test_aaaa_populated_on_no_mail(self) -> None:
        fake = FakeResolver(
            {"MX": resolver.NoAnswer, "A": ["1.2.3.4"], "AAAA": ["2607:f8b0::2"]}
        )
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "no_mail"
        assert r["aaaa"] == ["2607:f8b0::2"]

    def test_aaaa_populated_on_null_mx(self) -> None:
        # The null-MX branch previously discarded AAAA (`a, _aaaa, _ = ...`).
        fake = FakeResolver(
            {"MX": [(0, ".")], "A": ["1.2.3.4"], "AAAA": ["2001:db8::3"]}
        )
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "null_mx"
        assert r["aaaa"] == ["2001:db8::3"]

    def test_aaaa_empty_when_resolver_raises_for_aaaa(self) -> None:
        fake = FakeResolver(
            {"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"], "AAAA": resolver.Timeout}
        )
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "mail_ok"
        assert r["aaaa"] == []

    def test_aaaa_empty_on_skipped_input(self) -> None:
        r = resolver.check("foo.onion", FakeResolver({}), now=_FIXED_NOW)
        assert r["verdict"] == "error"
        assert r["aaaa"] == []

    def test_aaaa_empty_on_dead_domain(self) -> None:
        fake = FakeResolver({"MX": resolver.NXDomain})
        r = resolver.check("nonexistent-xyz.com", fake, now=_FIXED_NOW)
        assert r["verdict"] == "dead_domain"
        assert r["aaaa"] == []

    def test_aaaa_empty_on_error(self) -> None:
        fake = FakeResolver({"MX": resolver.Timeout})
        r = resolver.check("a.io", fake, now=_FIXED_NOW)
        assert r["verdict"] == "error"
        assert r["aaaa"] == []

    def test_aaaa_survives_cache_round_trip(self) -> None:
        fake = FakeResolver(
            {"MX": [(10, "mx.a.io.")], "A": ["1.2.3.4"], "AAAA": ["2001:db8::4"]}
        )
        cache = resolver.TTLCache(ttl_seconds=300, clock=_FakeClock(0.0))
        r1 = resolver.check("info@a.io", fake, now=_FIXED_NOW, cache=cache)
        r2 = resolver.check("a.io", fake, now=_FIXED_NOW, cache=cache)
        assert r1["aaaa"] == ["2001:db8::4"]
        assert r2["aaaa"] == ["2001:db8::4"]  # cached copy preserves aaaa too
