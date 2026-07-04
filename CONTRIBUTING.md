# Contributing

Thanks for considering a contribution to `dns-verify-mcp`. Please read the
**project boundary** below before opening a PR — it is the one thing this
project will not compromise on.

## Dev setup

This repo uses [`uv`](https://docs.astral.sh/uv/).

```bash
uv venv
uv pip install -e '.[dev]'
```

Or, without activating a venv yourself, let `uv` manage it per-command:

```bash
uv run --extra dev pytest -q
```

## Running the test suite

```bash
pytest              # offline unit tests (fake/injected resolvers, no network)
pytest --live        # also run live DNS smoke tests (needs network)
```

(Or `uv run --extra dev pytest -q` / `uv run --extra dev pytest -q --live` if
you're using `uv run` instead of an activated venv.)

## Lint and type gates

Both must pass clean before a PR is merged:

```bash
ruff check .
mypy src
```

(`uv run --extra dev ruff check .` / `uv run --extra dev mypy src` if using
`uv run`.) Fix findings in code, not by blanket-disabling rules — a per-line
`# noqa` / `# type: ignore` with a reason is acceptable where a rule genuinely
misfires.

## PR expectations

- Tests are required for new behaviour and bug fixes.
- `pytest`, `ruff check .`, and `mypy src` must all pass.
- Keep the result-dict schema uniform across all construction sites (normal,
  batch, batch-error-fallback) — schema parity is load-bearing.
- If you add or change a `verdict` or `reason` code, update the README
  (`### Reason codes` / verdict table) and `tests/test_docs.py` in the same
  PR — it's a docs-drift gate, not optional follow-up.

## The hard boundary: passive DNS only

This tool performs **passive DNS resolution only** — it reads public DNS
records (MX, A/AAAA, TXT) via an injected resolver and nothing else. It does
**NOT** send email, open SMTP connections, probe hosts, attempt zone
transfers, or call any third-party data broker / paid enrichment API. This is
enforced by `tests/test_docs.py::test_functional_code_is_grep_clean_of_banned_behaviour`,
which fails the build on banned markers (`smtplib`, `socket`, `RCPT TO`,
`shodan`, `nmap`, `masscan`, `axfr`, etc.) anywhere in the functional source.

**Contributions that add active probing, SMTP handshakes/mailbox probing, or
third-party enrichment/data-broker calls will be rejected**, regardless of how
useful the feature seems. If you want that kind of check, it belongs in a
separate tool your workflow calls alongside this one — not inside
`dns-verify-mcp`.
