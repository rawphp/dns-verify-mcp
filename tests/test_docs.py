"""Docs & safety regression checks (REQ-008).

Guards the README's required sections, the example registration config, and the
grep-clean safety invariant (no banned behaviour in functional code).
"""

from __future__ import annotations

import json
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
_SRC = _ROOT / "src" / "dns_verify_mcp"


def test_example_config_is_valid_and_registers_server() -> None:
    cfg = json.loads((_ROOT / "examples" / "claude_desktop_config.json").read_text())
    servers = cfg["mcpServers"]
    assert "dns-verify" in servers
    entry = servers["dns-verify"]
    assert entry["command"].endswith("dns-verify-mcp")
    assert isinstance(entry["args"], list)


def test_readme_has_all_required_sections() -> None:
    readme = (_ROOT / "README.md").read_text()
    required = [
        "## What it does NOT do",
        "## Verdict reference",
        "## Install",
        "## Run",
        "## MCP client registration",
        "SMTP",  # does-NOT list mentions SMTP
        "AXFR",  # does-NOT list mentions zone transfers
        "--http",  # http production mode
        "UDP/53",  # network note
        "DoH",  # DoH 443 note
    ]
    for marker in required:
        assert marker in readme, f"README missing: {marker}"


def test_readme_verdict_table_lists_all_six_verdicts() -> None:
    readme = (_ROOT / "README.md").read_text()
    for verdict in ("mail_ok", "null_mx", "no_mail", "dead_domain", "unsafe_resolution", "error"):
        assert f"`{verdict}`" in readme
    # error must be documented as neither pass nor fail
    assert "NOT a pass and NOT a fail" in readme


def test_readme_documents_reason_codes_and_private_flag() -> None:
    readme = (_ROOT / "README.md").read_text()
    assert "resolves_to_private" in readme
    assert "### Reason codes" in readme
    for code in (
        "has_usable_mx", "no_mx", "nxdomain", "resolves_to_private",
        "mx_resolves_to_private",
        "reserved_name", "invalid_input", "timeout", "servfail",
    ):
        assert f"`{code}`" in readme


def test_functional_code_is_grep_clean_of_banned_behaviour() -> None:
    # The safety invariant: no active probing / SMTP / scanning / broker code.
    # Disclaimer wording ("does NOT send mail / open SMTP connections") is allowed
    # in docstrings; these markers would only appear in *functional* code.
    banned_functional = [
        "smtplib",
        "import socket",
        "from socket",
        "RCPT TO",
        "shodan",
        "nmap",
        "masscan",
        "axfr",
    ]
    for py in _SRC.glob("*.py"):
        text = py.read_text().lower()
        for marker in banned_functional:
            assert marker.lower() not in text, f"{py.name} contains banned marker: {marker}"
