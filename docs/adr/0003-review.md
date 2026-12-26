# 0003. Keep personal state separate and explain each result

Date 2026-12-26 · Private Windows review

## Context
A mixed-topic channel could supply a high-view unrelated upload. One broken playlist could suppress healthy channels. Personal edits to tracked settings could end up in a source archive.

## Decision
Use documented upload IDs and reported video durations. Show Shorts status as unknown for connected results. Require the same term to occur within a single field of each pick. Keep an incomplete channel out of that read and protect its existing place. Keep personal settings, saved searches and receipts in ignored data/. Store each connection in one Windows vault record and verify the recipient before sending.

## Alternatives
An undocumented playlist identifier can stop working without notice. Length cannot verify video format. Applying a whole settings snapshot to reuse one search can unexpectedly change the scheduled hour.

## Consequences
Uploads up to three minutes may include other formats. A missing item can exclude that channel for one scan. Existing users must repeat account setup. Offline checks never establish live permission. Tests cover partial data, topic relevance, settings, recipient mismatch, Windows controls and the report contract in tests/test_reader.py, tests/test_review.py, tests/test_setup.py and tests/test_window.py.

## Revisit when
A documented Shorts flag becomes available or the provider clarifies a production distribution model.
