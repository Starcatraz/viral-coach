# Reviewing changes

This is a private review build. Public licensing and distribution are pending. No public reuse permission has been granted.

Use Python 3.12+ with Tk on Windows. Run the demo without third-party packages. The full test suite needs tzdata on Windows. It does not need credentials, connected services or an actual Telegram chat. Use a fresh extraction and a separate test environment.

    py -3.12 -m venv .venv
    $python = '.\.venv\Scripts\python.exe'
    & $python -m pip install tzdata
    & $python -B -m unittest discover -s tests -v
    & $python -B run.py demo --json
    & '.\Start Viral Coach.cmd' --window-check

Use an already approved Ruff tool for optional code checks.

    ruff check .
    ruff format --check .

Start with a failing offline test. Keep changes small. Review the staged file names and diff for credentials, saved filters, local paths, personal details and generated reports. Scan for secrets before sharing. Package a clean commit with git archive. Never zip a working installation.

For behavior checks follow [the review checklist](TRIAL.md). For design history see [delivery claims](docs/adr/0001-local-delivery.md), [desktop](docs/adr/0002-desktop.md) and [source boundaries](docs/adr/0003-review.md).
