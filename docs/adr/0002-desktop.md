# 0002. Share one offline simulation between Windows and other assistants

Date 2026-12-26 · Viral Coach · Accepted for desktop trial · Astra

## Context
The first console demo left no evidence after the window closed. A friend needs a readable interface and another assistant needs a safe way to inspect the same result.

## Decision
Use the Python distribution's Tk controls and a versioned JSON report. Both call the same simulated reader and duplicate prevention logic. Persist only a timestamp, result, counters and no-send flag. Keep handoff content on an allowlist. Keep check and preview behind confirmation and keep sending out of the desktop app.

## Alternatives
A web service adds a running process and another trust boundary. A static mock cannot demonstrate real settings and deduplication. The Windows trial still requires Python with Tk, a cost accepted to keep the package small and editable.

## Consequences
Opening a screen cannot identify who ran a prior check. A successful check cannot establish live connectivity. A fixed date allows the sample to work without tzdata. The real schedule still uses the Pacific and owner time zones. The settings editor changes an allowlist, detects external edits and backs up the previous file. See tests/test_desktop.py and tests/test_window.py.

## Revisit when
The owner wants signed standalone distribution, multi-user operation or a separate weekly coach.
