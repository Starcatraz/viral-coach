# 0001. Reserve each delivery in SQLite before sending

Date 2026-12-26 · Accepted for trial · Viral Coach · Astra

## Context
A Windows PC can wake late, start two jobs together or lose the Telegram response. The owner wants one private message per morning. Public statistics have a separate retention limit.

## Decision
Use Python 3.12, SQLite and a local calendar key. A transaction claims the slot. Another reserves the exact video IDs before sending. Only explicit rejection frees the IDs. A stale preparation claim can be replaced after an hour. A sending claim cannot be recovered automatically. The offline demo uses the same rules with a synthetic transport. Connected setup selects the Windows vault directly.

## Options rejected
A background server adds unnecessary state. Repeating an uncertain network request risks duplicate messages. Whole-file backups preserve expired statistics.

## Consequences
A lost response can cost a morning. The next delivery warns once. Weekly allowlisted copies preserve job history and future owner tables. The demo needs no vault. Tests live in tests/test_base.py, tests/test_finder.py and tests/test_connection.py.

## Revisit when
Multiple machines, a different chat provider or an approved weekly coach change delivery semantics.
