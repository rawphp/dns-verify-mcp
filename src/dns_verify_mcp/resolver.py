"""Pure DNS-verification logic for dns-verify-mcp.

This module contains NO ``mcp`` imports and performs **passive DNS resolution
only**. It never sends mail, opens SMTP connections, probes hosts, attempts
zone transfers, or calls any third-party API — it reads public DNS records
(MX, A/AAAA, TXT) via an injected resolver callable and nothing else.

The logic is deliberately resolver-injectable so it can be unit-tested with no
network. ``normalise`` derives the DNS name to check from arbitrary input.
Later REQs add ``resolve(name, resolver_fn)`` (the verdict decision tree) and
the concrete system/DoH backends plus the TTL cache.
"""

from __future__ import annotations

import ipaddress
import os
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import TYPE_CHECKING
from urllib.parse import urlsplit

if TYPE_CHECKING:
    import httpx

# ---------------------------------------------------------------------------
# Resolver contract
# ---------------------------------------------------------------------------
#
# The injected ``resolver_fn`` has signature ``(name: str, rdtype: str) -> list``
# where an "MX" query returns a list of ``(priority, exchange)`` tuples, an
# "A"/"AAAA" query returns a list of address strings, and a "TXT" query returns
# a list of strings. On failure it raises one of the typed errors below. Keeping
# the errors defined here (not dnspython's) means the pure verdict logic is fully
# decoupled and unit-testable with no network; the concrete backends (REQ-004)
# translate dnspython exceptions into these types.


class DNSLookupError(Exception):
    """Base class for the resolver_fn error contract."""


class NXDomain(DNSLookupError):
    """The queried name does not exist in DNS (NXDOMAIN)."""


class NoAnswer(DNSLookupError):
    """The name exists but has no record of the requested type (NODATA)."""


class Timeout(DNSLookupError):
    """Transient failure: the query timed out."""


class ServFail(DNSLookupError):
    """Server-side failure: SERVFAIL or no reachable nameservers."""


ResolverFn = Callable[[str, str], list]

# RFC 6761 / RFC 2606 / RFC 7686 / RFC 9476 special-use and reserved top-level
# labels that must never be looked up in public DNS. Checked against the final
# label of the host. `arpa` covers the whole in-addr.arpa / ip6.arpa family.
_RESERVED_TLDS: frozenset[str] = frozenset(
    {
        "localhost",
        "local",
        "test",
        "example",
        "invalid",
        "internal",
        "onion",
        "alt",
        "arpa",
    }
)

# RFC 2606 reserved second-level domains. These have non-reserved final labels
# (com/net/org) so they need an explicit last-two-labels check. Subdomains of
# these are reserved too.
_RESERVED_SLDS: frozenset[str] = frozenset(
    {"example.com", "example.net", "example.org"}
)


def _is_disallowed_ip(ip_str: str) -> bool:
    """True if a resolved address is private / loopback / link-local / reserved /
    unspecified / multicast — i.e. not a legitimate public mail target.

    Used to judge *resolved* A/AAAA addresses (a public address is allowed; this
    is NOT the input IP-literal check, which skips all IP literals). IPv4-mapped
    IPv6 (``::ffff:10.0.0.5``) is unwrapped to its embedded v4 first. Never
    raises: a non-IP string returns False.
    """
    try:
        ip = ipaddress.ip_address(ip_str.strip())
    except ValueError:
        return False
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    # `not is_global` follows Python's IANA special-purpose registry: it excludes
    # private, loopback, link-local, reserved, multicast, unspecified, AND
    # shared-address space / CGNAT (100.64.0.0/10) — which `is_private` misses on
    # some versions. Belt-and-suspenders OR of the explicit flags for clarity.
    return not ip.is_global or ip.is_multicast or ip.is_unspecified


@dataclass(frozen=True)
class Normalised:
    """Result of :func:`normalise`.

    Exactly one of ``domain`` / ``skip_reason`` is set. ``domain`` is the
    punycode (IDNA-encoded), lowercased DNS name to query. ``skip_reason`` is a
    human-readable explanation when the input must not be resolved (IP literal,
    reserved name, or malformed input).
    """

    raw: str
    domain: str | None = None
    skip_reason: str | None = None
    skip_code: str | None = None  # machine reason: reserved_name | invalid_input

    @property
    def skipped(self) -> bool:
        return self.domain is None


def _extract_host(raw: str) -> str | None:
    """Pull the bare host out of an email, bare domain, or URL.

    Uses ``urlsplit`` (with a ``//`` prefix when no scheme is present) so that
    userinfo (``user@``), scheme, path, query, and port are all discarded and
    IPv6 brackets are unwrapped in one robust step. Returns the lowercased host
    with any trailing dot stripped, or ``None`` if no host is present.
    """
    s = raw.strip()
    if not s:
        return None
    # Ensure urlsplit populates netloc even when the scheme is absent.
    candidate = s if "://" in s else "//" + s
    try:
        host = urlsplit(candidate).hostname
    except ValueError:
        return None
    if not host:
        return None
    return host.rstrip(".")


def normalise(raw: str) -> Normalised:
    """Derive the DNS name to check from an email, bare domain, or URL.

    - takes the part after the last ``@`` (mail domain / drops URL userinfo);
    - strips scheme, path, port, query, and surrounding whitespace;
    - lowercases and strips a trailing dot;
    - converts IDN / Unicode to punycode (IDNA);
    - skips IP literals, ``localhost``, RFC 6761/2606 reserved TLDs
      (``.localhost``/``.local``/``.test``/``.example``/``.invalid``),
      ``.internal``, and single-label bare names.

    Never raises: malformed input yields a ``Normalised`` with ``skip_reason``.
    The IP / reserved-name checks run on the raw host **before** IDNA encoding,
    so an IPv6 literal (e.g. ``[::1]``) is a clean skip rather than an exception.
    """
    host = _extract_host(raw)
    if not host:
        return Normalised(
            raw=raw, skip_reason="no resolvable host in input", skip_code="invalid_input"
        )

    host = host.lower()

    # IP literals (v4 or v6, bracketed or bare) — never resolve.
    try:
        ipaddress.ip_address(host)
        return Normalised(
            raw=raw,
            skip_reason=f"input is an IP literal: {host}",
            skip_code="invalid_input",
        )
    except ValueError:
        pass

    if host == "localhost":
        return Normalised(
            raw=raw, skip_reason="input is localhost", skip_code="reserved_name"
        )

    if "." not in host:
        return Normalised(
            raw=raw,
            skip_reason=f"single-label / non-public name: {host}",
            skip_code="reserved_name",
        )

    last_label = host.rsplit(".", 1)[-1]
    if last_label in _RESERVED_TLDS:
        return Normalised(
            raw=raw,
            skip_reason=f"reserved/special-use TLD: .{last_label}",
            skip_code="reserved_name",
        )

    second_level = ".".join(host.rsplit(".", 2)[-2:])
    if second_level in _RESERVED_SLDS:
        return Normalised(
            raw=raw,
            skip_reason=f"reserved second-level domain: {second_level}",
            skip_code="reserved_name",
        )

    # IDN -> punycode. Prefer the `idna` package (a dnspython dependency) and
    # fall back to the stdlib codec; any failure is a clean skip.
    try:
        domain = _to_punycode(host)
    except Exception as exc:  # noqa: BLE001 - never raise out of normalise
        return Normalised(
            raw=raw,
            skip_reason=f"invalid domain name: {exc}",
            skip_code="invalid_input",
        )

    return Normalised(raw=raw, domain=domain)


def _to_punycode(host: str) -> str:
    """Encode a (possibly Unicode) host to an ASCII punycode DNS name."""
    if host.isascii():
        return host
    try:
        import idna  # provided transitively by dnspython

        return idna.encode(host, uts46=True).decode("ascii")
    except ImportError:
        return host.encode("idna").decode("ascii")


# ---------------------------------------------------------------------------
# Verdict decision tree (pure, resolver-injectable)
# ---------------------------------------------------------------------------

_NOTE_MX_OK = (
    "Domain publishes {n} MX host(s); can receive mail. MX proves the domain "
    "accepts mail, not that a specific mailbox exists."
)
_NOTE_NULL_MX = (
    "RFC 7505 null MX (0 .) — domain explicitly refuses mail. Do not send."
)
_NOTE_NO_MAIL = (
    "Domain resolves (A/AAAA) but publishes no MX. Implicit MX via A is legal "
    "per RFC 5321, but for cold outreach treat absence of MX as a bounce risk "
    "— do not send."
)
_NOTE_NO_RECORDS = (
    "Domain exists but publishes neither MX nor A/AAAA records — cannot receive "
    "mail; treat as a bounce risk, do not send."
)
_NOTE_DEAD = "NXDOMAIN — domain does not exist in DNS. Strong dead-lead signal."
_NOTE_UNVERIFIED = (
    "Treat as unverified — retry or check manually; not a pass and not a fail."
)
_NOTE_UNSAFE = (
    "Domain resolves to a disallowed (private/loopback/link-local/reserved) IP "
    "[{ips}] — looks internal / split-horizon, not a real external mail target. "
    "Do not send; flag as internal/suspicious."
)
_NOTE_MX_UNSAFE = (
    "MX exchange resolves to a disallowed (private/loopback/link-local/reserved) "
    "IP [{offenders}] — mail would route to an internal/split-horizon host. "
    "Do not send; flag as internal/suspicious."
)

# Stable machine-readable reason codes, one per verdict/skip path, so callers can
# branch on cause without parsing the free-text error/notes.
_REASON_MAIL_OK = "has_usable_mx"
_REASON_NULL_MX = "null_mx"
_REASON_NO_MX = "no_mx"
_REASON_NXDOMAIN = "nxdomain"
_REASON_UNSAFE = "resolves_to_private"
_REASON_MX_UNSAFE = "mx_resolves_to_private"
_REASON_TIMEOUT = "timeout"
_REASON_SERVFAIL = "servfail"


def _utc_now_iso(now: datetime | None = None) -> str:
    dt = now or datetime.now(timezone.utc)
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _base_result(domain: str | None, resolver_label: str, checked_at: str) -> dict:
    return {
        "input": None,
        "domain": domain,
        "verdict": "error",
        "resolves": False,
        "has_mx": False,
        "null_mx": False,
        "mx": [],
        "a": [],
        "aaaa": [],
        "spf_present": False,
        "resolves_to_private": False,
        "reason": None,
        "resolver": resolver_label,
        "checked_at": checked_at,
        "error": None,
        "notes": "",
    }


def _mx_fields(item: tuple[int, str]) -> tuple[int, str]:
    """Coerce a resolver MX record into ``(priority, exchange)``."""
    priority, exchange = item
    return int(priority), str(exchange)


def _is_null_mx(mx_raw: list) -> bool:
    """RFC 7505 null MX: exactly one record, priority 0, exchange ``.``.

    Evaluated BEFORE exchange normalisation so stripping the trailing dot
    cannot erase the signal.
    """
    if len(mx_raw) != 1:
        return False
    priority, exchange = _mx_fields(mx_raw[0])
    return priority == 0 and exchange.rstrip(".") == ""


def _normalise_mx(mx_raw: list) -> list[dict]:
    """Sort ascending by priority; lowercase + strip trailing dot on exchange."""
    out: list[dict] = []
    for item in mx_raw:
        priority, exchange = _mx_fields(item)
        exchange = exchange.lower().rstrip(".")
        if exchange == "":
            continue  # defensive: null placeholder handled separately
        out.append({"priority": priority, "exchange": exchange})
    out.sort(key=lambda m: (m["priority"], m["exchange"]))
    return out


def _gather_addresses(
    domain: str, resolver_fn: ResolverFn
) -> tuple[list[str], list[str], bool]:
    """Return (IPv4 list, IPv6 list, resolves).

    ``resolves`` is true if any A or AAAA exists. Both address families are
    returned so the resolved-IP guard can inspect them; a transient A/AAAA
    failure is swallowed (returns empty) so it cannot by itself fail a domain
    that already has usable MX.
    """
    try:
        a = [str(r) for r in resolver_fn(domain, "A")]
    except DNSLookupError:
        a = []
    try:
        aaaa = [str(r) for r in resolver_fn(domain, "AAAA")]
    except DNSLookupError:
        aaaa = []
    return a, aaaa, bool(a or aaaa)


def _spf_present(domain: str, resolver_fn: ResolverFn) -> bool:
    """True if any TXT record begins ``v=spf1``. Advisory — failures are False."""
    try:
        records = resolver_fn(domain, "TXT")
    except DNSLookupError:
        return False
    for rec in records:
        text = str(rec).strip().strip('"')
        if text.lower().startswith("v=spf1"):
            return True
    return False


def _finalise(result: dict, verdict: str, notes: str, reason: str) -> dict:
    result["verdict"] = verdict
    result["notes"] = notes
    result["reason"] = reason
    return result


def _as_error(result: dict, message: str, reason: str) -> dict:
    result["verdict"] = "error"
    result["error"] = message
    result["reason"] = reason
    result["notes"] = f"{message}. {_NOTE_UNVERIFIED}"
    return result


def resolve_domain(
    domain: str,
    resolver_fn: ResolverFn,
    resolver_label: str,
    checked_at: str,
) -> dict:
    """Run the verdict decision tree for an already-normalised domain."""
    result = _base_result(domain, resolver_label, checked_at)

    # --- MX: the primary signal -------------------------------------------
    try:
        mx_raw = resolver_fn(domain, "MX")
    except NXDomain:
        return _finalise(result, "dead_domain", _NOTE_DEAD, _REASON_NXDOMAIN)
    except NoAnswer:
        mx_raw = []
    except ServFail as exc:  # SERVFAIL / no nameservers
        return _as_error(result, f"MX lookup failed: {exc}", _REASON_SERVFAIL)
    except DNSLookupError as exc:  # timeout (and any other transient)
        return _as_error(result, f"MX lookup failed: {exc}", _REASON_TIMEOUT)

    # Null MX detected before normalisation.
    if _is_null_mx(mx_raw):
        result["null_mx"] = True
        a, aaaa, _ = _gather_addresses(domain, resolver_fn)
        result["a"] = a
        result["aaaa"] = aaaa
        result["resolves"] = True  # a published (null) MX record proves the name exists
        result["spf_present"] = _spf_present(domain, resolver_fn)
        return _finalise(result, "null_mx", _NOTE_NULL_MX, _REASON_NULL_MX)

    mx = _normalise_mx(mx_raw)
    result["mx"] = mx
    result["has_mx"] = bool(mx)

    # --- A / AAAA: does the name resolve at all? --------------------------
    a, aaaa, resolves = _gather_addresses(domain, resolver_fn)
    result["a"] = a
    result["aaaa"] = aaaa
    result["resolves"] = resolves or result["has_mx"]

    # --- TXT / SPF: advisory ----------------------------------------------
    result["spf_present"] = _spf_present(domain, resolver_fn)

    # --- Resolved-IP guard: any disallowed A/AAAA overrides the verdict ----
    disallowed = [ip for ip in (a + aaaa) if _is_disallowed_ip(ip)]
    if disallowed:
        result["resolves_to_private"] = True
        return _finalise(
            result,
            "unsafe_resolution",
            _NOTE_UNSAFE.format(ips=", ".join(disallowed)),
            _REASON_UNSAFE,
        )

    # --- MX-exchange guard: every published exchange must resolve to a public
    #     IP too, or mail would route to an internal/split-horizon host even
    #     though the domain's own A/AAAA are public. Runs only once the
    #     domain's own guard above has passed. Transient exchange-lookup
    #     failures are swallowed by _gather_addresses (advisory), mirroring
    #     the domain-level rule: an exchange that fails to resolve never
    #     downgrades the verdict.
    exchange_hits = []
    for mx_entry in mx:
        exchange = mx_entry["exchange"]
        ex_a, ex_aaaa, _ = _gather_addresses(exchange, resolver_fn)
        for ip in ex_a + ex_aaaa:
            if _is_disallowed_ip(ip):
                exchange_hits.append(f"{exchange}->{ip}")
    if exchange_hits:
        result["resolves_to_private"] = True
        return _finalise(
            result,
            "unsafe_resolution",
            _NOTE_MX_UNSAFE.format(offenders=", ".join(exchange_hits)),
            _REASON_MX_UNSAFE,
        )

    # --- verdict -----------------------------------------------------------
    if result["has_mx"]:
        return _finalise(result, "mail_ok", _NOTE_MX_OK.format(n=len(mx)), _REASON_MAIL_OK)
    if result["resolves"]:
        return _finalise(result, "no_mail", _NOTE_NO_MAIL, _REASON_NO_MX)
    return _finalise(result, "no_mail", _NOTE_NO_RECORDS, _REASON_NO_MX)


def check(
    raw: str,
    resolver_fn: ResolverFn,
    resolver_label: str = "system",
    now: datetime | None = None,
    cache: TTLCache | None = None,
) -> dict:
    """Normalise ``raw`` then resolve it, returning the documented result dict.

    Never raises: a skipped input or an unexpected error yields
    ``verdict: "error"`` with a message. ``raw`` is echoed as ``input`` and the
    derived DNS name as ``domain``. When a ``cache`` is supplied, successful
    results are memoised by normalised domain so duplicate inputs (e.g. within a
    batch) are not re-queried; ``error`` results are never cached.
    """
    checked_at = _utc_now_iso(now)
    try:
        normalised = normalise(raw)
        if normalised.domain is None:
            result = _base_result(None, resolver_label, checked_at)
            result["input"] = raw
            return _as_error(
                result,
                f"input skipped: {normalised.skip_reason}",
                normalised.skip_code or "invalid_input",
            )
        if cache is not None:
            cached = cache.get(normalised.domain)
            if cached is not None:
                result = dict(cached)
                result["input"] = raw
                return result
        result = resolve_domain(
            normalised.domain, resolver_fn, resolver_label, checked_at
        )
        result["input"] = raw
        if cache is not None and result["verdict"] != "error":
            cache.set(normalised.domain, dict(result))
        return result
    except Exception as exc:  # noqa: BLE001 - the tool must never raise
        result = _base_result(None, resolver_label, checked_at)
        result["input"] = raw
        return _as_error(result, f"unexpected error: {exc}", _REASON_TIMEOUT)


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Config:
    """Runtime configuration, sourced from environment variables."""

    timeout: float = 3.0
    cache_ttl: int = 300
    resolver: str = "system"  # "system" | "doh"
    doh_url: str = "https://dns.google/resolve"


def config_from_env(env: Mapping[str, str] | None = None) -> Config:
    """Build a :class:`Config` from ``DNS_VERIFY_*`` env vars with defaults."""
    env = env if env is not None else os.environ
    return Config(
        timeout=float(env.get("DNS_VERIFY_TIMEOUT", "3.0")),
        cache_ttl=int(env.get("DNS_VERIFY_CACHE_TTL", "300")),
        resolver=env.get("DNS_VERIFY_RESOLVER", "system").strip().lower(),
        doh_url=env.get("DNS_VERIFY_DOH_URL", "https://dns.google/resolve"),
    )


# ---------------------------------------------------------------------------
# Concrete resolver backends
# ---------------------------------------------------------------------------
#
# Each backend implements the ResolverFn contract: return a list of records, or
# raise NXDomain / NoAnswer / Timeout. Both are interchangeable behind that
# contract so resolve_domain() is backend-agnostic.


def system_resolver_fn(name: str, rdtype: str, timeout: float = 3.0) -> list:
    """Resolve via the system resolver (dnspython, UDP/53)."""
    import dns.exception
    import dns.resolver

    try:
        answers = dns.resolver.resolve(name, rdtype, lifetime=timeout)
    except dns.resolver.NXDOMAIN as exc:
        raise NXDomain(name) from exc
    except dns.resolver.NoAnswer as exc:
        raise NoAnswer(name) from exc
    except dns.resolver.NoNameservers as exc:  # SERVFAIL
        raise ServFail(f"no nameservers / SERVFAIL for {name}") from exc
    except dns.exception.Timeout as exc:
        raise Timeout(f"timeout resolving {name}") from exc
    except dns.exception.DNSException as exc:
        raise ServFail(f"DNS error resolving {name}: {exc}") from exc

    if rdtype == "MX":
        return [(int(r.preference), r.exchange.to_text()) for r in answers]
    if rdtype == "TXT":
        return [
            "".join(
                s.decode("utf-8", "replace") if isinstance(s, bytes) else str(s)
                for s in r.strings
            )
            for r in answers
        ]
    return [r.to_text() for r in answers]


_DOH_TYPE = {"A": 1, "AAAA": 28, "MX": 15, "TXT": 16}


def doh_resolver_fn(
    name: str,
    rdtype: str,
    *,
    url: str = "https://dns.google/resolve",
    timeout: float = 3.0,
    client: httpx.Client | None = None,
) -> list:
    """Resolve via DNS-over-HTTPS JSON API (outbound 443 only).

    Maps the JSON ``Status`` field to the ResolverFn error contract: Status 0
    (NOERROR) with matching answers → records; Status 0 with no matching answer
    → NoAnswer; Status 3 → NXDomain; anything else / HTTP failure → Timeout.
    """
    import httpx

    owns_client = client is None
    if client is None:
        client = httpx.Client(timeout=timeout)
    try:
        try:
            resp = client.get(
                url,
                params={"name": name, "type": rdtype},
                headers={"accept": "application/dns-json"},
                timeout=timeout,
            )
        except httpx.HTTPError as exc:
            raise Timeout(f"DoH request failed: {exc}") from exc
        if resp.status_code != 200:
            raise Timeout(f"DoH HTTP {resp.status_code}")
        try:
            data = resp.json()
        except ValueError as exc:
            raise Timeout(f"DoH returned invalid JSON: {exc}") from exc

        status = data.get("Status")
        if status == 3:
            raise NXDomain(name)
        if status != 0:
            raise ServFail(f"DoH status {status}")  # 2=SERVFAIL, etc.

        want = _DOH_TYPE.get(rdtype)
        answers = [a for a in data.get("Answer", []) if a.get("type") == want]
        if not answers:
            raise NoAnswer(name)

        if rdtype == "MX":
            out: list = []
            for a in answers:
                parts = str(a.get("data", "")).split(None, 1)
                if len(parts) == 2:
                    out.append((int(parts[0]), parts[1]))
            if not out:
                raise NoAnswer(name)
            return out
        if rdtype == "TXT":
            return [str(a.get("data", "")).strip('"') for a in answers]
        return [str(a.get("data", "")) for a in answers]
    finally:
        if owns_client:
            client.close()


def make_resolver_fn(
    config: Config, client: httpx.Client | None = None
) -> tuple[ResolverFn, str]:
    """Return ``(resolver_fn, label)`` for the configured backend.

    ``client`` (an httpx.Client) is optional and only used by the DoH backend;
    supplying one lets the server reuse a single connection pool.
    """
    if config.resolver == "doh":
        import httpx

        owned = client or httpx.Client(timeout=config.timeout)

        def _doh(name: str, rdtype: str) -> list:
            return doh_resolver_fn(
                name, rdtype, url=config.doh_url, timeout=config.timeout, client=owned
            )

        return _doh, "doh"

    def _system(name: str, rdtype: str) -> list:
        return system_resolver_fn(name, rdtype, timeout=config.timeout)

    return _system, "system"


# ---------------------------------------------------------------------------
# In-memory TTL cache (keyed by normalised domain)
# ---------------------------------------------------------------------------


class TTLCache:
    """Tiny in-process TTL cache. ``clock`` returns monotonic seconds."""

    def __init__(self, ttl_seconds: float, clock: Callable[[], float] | None = None):
        self.ttl = ttl_seconds
        self._clock = clock or time.monotonic
        self._store: dict[str, tuple[float, dict]] = {}

    def get(self, key: str) -> dict | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        stored_at, value = entry
        if self._clock() - stored_at > self.ttl:
            self._store.pop(key, None)
            return None
        return value

    def set(self, key: str, value: dict) -> None:
        self._store[key] = (self._clock(), value)

    def __len__(self) -> int:
        return len(self._store)
