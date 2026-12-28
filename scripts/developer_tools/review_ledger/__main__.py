"""Command line entry point for the offline review ledger."""

import argparse
import sqlite3
import sys
from pathlib import Path

from . import store


def _parser():
    parser = argparse.ArgumentParser(description="Record and report independent translation review findings.")
    parser.add_argument("--db", required=True, type=Path, help="Explicit path to a dedicated review ledger.")
    actions = parser.add_subparsers(dest="action", required=True)

    add = actions.add_parser("import", help="Import a UTF-8 review report.")
    add.add_argument("file", type=Path)

    decide = actions.add_parser("decide", help="Record a finding decision in the ledger.")
    decide.add_argument("id", type=int)
    decide.add_argument("status", choices=store.DECISIONS)
    decide.add_argument("--reason", required=True)

    report = actions.add_parser("report", help="Print a Markdown review report.")
    report.add_argument("project")
    report.add_argument("locale")
    return parser


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        if args.action == "import":
            if args.db.resolve() == args.file.resolve():
                raise store.LedgerError("--db and the input report must be different files")
            report = store.load_report(args.file)
            store.import_report(args.db, report)
            print(f"Imported observations for {len(report['entries'])} entries.")
        elif args.action == "decide":
            store.decide(args.db, args.id, args.status, args.reason)
            print(f"Recorded {args.status} for finding {args.id}.")
        else:
            from .render import render_report

            rows = store.report_rows(args.db, args.project, args.locale)
            print(render_report(args.project, args.locale, rows).rstrip("\n"))
    except (OSError, sqlite3.Error, ValueError) as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    raise SystemExit(main())
