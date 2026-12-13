# Rebuilding a searchable catalog during an update

Predeclared outcomes for a separate original workload using the SQLite CLI already installed on the QNX guest. Two authoritative items have quantities 30 and 12. The release publishes a derived search table with their normalized labels. In the split-transaction strategy a controlled writer stop after committing the delete should leave an empty table. When deletion is inside an open transaction, closing the writer before commit should preserve both legacy labels. In either case rebuilding from the authoritative table in a transaction should yield the two expected normalized rows and preserve both authoritative quantities. Read back from a separate SQLite process at every checkpoint.

This experiment exercises transaction isolation and reconstruction of a derived table. Its two failure histories are distinguishable. The stop is an orderly process exit at end of input. No hardware power interruption or SQLite process crash is modeled. The installed CLI and library are third-party software. The SQL workload, challenge model and evaluation are project-authored.

The first collection mixed SQLite configuration warnings and JSON on stdout. It failed evidence parsing. Its raw transcript is retained as a failed acquisition. The final successful adapter archives the complete SQLite stdout and validates its index after removing only the exact warning line. SQLite 3.50.4 ran on the existing QNX 8 x86-64 guest. The four checkpoint observations matched the declared results. The checker accepted a three-node, two-choice policy. The commercial runtime build configuration is unknown. [Failed collection](../../evidence/acquisition-notes/sqlite-first) · [Sealed acquisition](../../evidence/challenges/qnx-sqlite-catalog)

```sh
python3 -m engine.passport challenges/sqlite-catalog.json --bundle evidence/challenges/qnx-sqlite-catalog --certificate evidence/certificates/sqlite-catalog.json --require-native
python3 scripts/sqlite_catalog.py --output .continuum/new-catalog-run
```

The second command requires an authorized, authenticated running target with sqlite3 available. It creates a disposable guest directory and uses the shared run lock.
