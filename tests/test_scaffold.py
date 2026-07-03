"""Scaffold-level tests: package imports and the --live gating works."""

from __future__ import annotations

import pytest

import dns_verify_mcp


def test_package_imports_and_has_version() -> None:
    assert isinstance(dns_verify_mcp.__version__, str)
    assert dns_verify_mcp.__version__


@pytest.mark.live
def test_live_marker_runs_only_under_live_flag(request: pytest.FixtureRequest) -> None:
    # Marked `live`: collected-and-skipped without --live, and only executes when
    # --live is passed. Reaching the body at all proves the flag is active.
    assert request.config.getoption("--live") is True
