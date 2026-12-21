"""Explicit maintainer-only spot audit. Run as a module from the Remis checkout."""

import argparse
from decimal import InvalidOperation
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

from scripts.developer_tools import completed_project_audit_store as store


def require_private_path(root, path):
    resolved = path.resolve()
    if not resolved.is_relative_to(root) or any(
        (parent / ".git").exists() for parent in (resolved, *resolved.parents)
    ):
        raise ValueError("Audit files must stay in the user-local audit directory outside Git worktrees")
    return resolved


def private_root():
    if os.name == "nt":
        local = Path(os.environ["LOCALAPPDATA"])
        if not local.is_absolute() or local.drive.startswith("\\\\"):
            raise ValueError("LOCALAPPDATA must be on a local drive")
    else:
        local = Path.home() / ".local" / "state"
    path = (local / "Remis" / "maintainer-audits").resolve()
    if not path.is_relative_to(local.resolve()) or (os.name == "nt" and path.drive.startswith("\\\\")):
        raise ValueError("Audit storage must stay under local application data")
    return require_private_path(path, path)


def read_json(root, path):
    with require_private_path(root, path).open(encoding="utf-8-sig") as stream:
        data = json.load(stream)
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object")
    return data


def write_private(directory, prefix, data):
    with tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", prefix=prefix, suffix=".json", dir=directory, delete=False
    ) as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2, allow_nan=False)
        stream.write("\n")
        return {"private_file": stream.name}


def arguments(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("start", "pending", "record", "report", "evidence"):
        command = commands.add_parser(name)
        command.add_argument("--project", required=True)
        command.add_argument("--audit-id", required=True)
    start = commands.choices["start"]
    start.add_argument("--job", required=True)
    start.add_argument("--version", required=True)
    source = start.add_mutually_exclusive_group()
    source.add_argument("--snapshot", type=Path, help="Verified, complete population in the private directory")
    source.add_argument("--native-batch", action="store_true", help="Read an already-applied Native Batch job")
    start.add_argument("--port", type=int, default=os.getenv("REMIS_BACKEND_PORT", "1453"))
    start.add_argument("--seed")
    start.add_argument("--released-percent", default="5")
    start.add_argument("--flagged-percent", default="25")
    start.add_argument("--released-minimum", type=int, default=60)
    start.add_argument("--batch-size", type=int, default=20)
    commands.choices["pending"].add_argument("--batch", required=True, type=int)
    commands.choices["record"].add_argument("--results", required=True, type=Path)
    return parser.parse_args(argv)


def run(args, root):
    project_id = store.require_text(args.project, "project")
    audit_id = store.require_text(args.audit_id, "audit ID")
    directory = require_private_path(root, root / store.fingerprint([project_id, audit_id]))
    path = require_private_path(root, directory / "audit.sqlite3")
    if args.command == "start":
        identity = {"project_id": project_id, "audit_id": audit_id,
                    "job_id": store.require_text(args.job, "job"), "version": store.require_text(args.version, "version")}
        if args.snapshot:
            snapshot = read_json(root, args.snapshot)
        elif args.native_batch:
            from scripts.developer_tools.completed_project_audit_batch import read_native_snapshot
            snapshot = read_native_snapshot(project_id, args.job, args.version, args.port)
        else:
            from scripts.developer_tools.completed_project_audit_source import read_snapshot
            snapshot = read_snapshot(project_id, args.job, args.version, args.port)
        settings = {field: vars(args)[field] for field in (
            "released_percent", "flagged_percent", "released_minimum", "batch_size"
        )}
        root.mkdir(parents=True, mode=0o700, exist_ok=True)
        directory.mkdir(mode=0o700, exist_ok=True)
        store.freeze(path, identity, snapshot, settings, args.seed)
        return store.report(path)
    if not path.is_file():
        raise ValueError("Audit not found for this project and audit ID")
    if args.command == "pending":
        packet = store.pending(path, args.batch)
        if not packet["entries"]:
            return {"batch": args.batch, "pending": 0}
        return {"batch": args.batch, "pending": len(packet["entries"]),
                **write_private(directory, f"batch-{args.batch}-", packet)}
    if args.command == "record":
        added = store.record_reviews(path, read_json(root, args.results))
        return {"added": added}
    if args.command == "evidence":
        return write_private(directory, "evidence-", store.report(path, include_findings=True))
    return store.report(path)


def main(argv=None):
    args = arguments(argv)
    try:
        result = run(args, private_root())
    except (OSError, ValueError, InvalidOperation, sqlite3.Error) as exc:
        print(f"Audit stopped. {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
