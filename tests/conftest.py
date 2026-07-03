"""Pytest configuration for dns-verify-mcp.

Registers the ``--live`` command-line flag and the ``live`` marker so that
network-dependent smoke tests are skipped by default and only run when the
operator explicitly opts in with ``pytest --live``.
"""

from __future__ import annotations

import pytest


def pytest_addoption(parser: pytest.Parser) -> None:
    parser.addoption(
        "--live",
        action="store_true",
        default=False,
        help="run live DNS smoke tests (requires outbound network / DNS)",
    )


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line(
        "markers",
        "live: requires live network DNS; skipped unless --live is passed",
    )


def pytest_collection_modifyitems(
    config: pytest.Config, items: list[pytest.Item]
) -> None:
    if config.getoption("--live"):
        return
    skip_live = pytest.mark.skip(reason="need --live option to run")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip_live)
