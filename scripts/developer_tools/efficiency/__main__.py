"""Generate an offline baseline from the selected, retained translation jobs."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from unittest.mock import patch

from .records import audit_task, linked, summary
from .repairs import audit_repair
from .report import render

VOCAB = "fb374d419588a4632f3f557e76b4b70aebbca790"
SHA = "446a9538cb6c348e3516120d7c08b09f57c36495e2acfffe59a5bf8b0cfb1a2d"


def offline_counter(cache):
    # Fail closed on cache misses, including a different tiktoken vocabulary URL.
    if hashlib.sha256((cache / VOCAB).read_bytes()).hexdigest() != SHA:
        raise ValueError("Invalid local vocabulary")
    import tiktoken
    import tiktoken.load
    with patch.dict(os.environ, TIKTOKEN_CACHE_DIR=str(cache)), patch.object(
        tiktoken.load, "read_file", side_effect=ValueError("Network fetch disabled")
    ):
        encoder = tiktoken.get_encoding("o200k_base")
    return lambda text: len(encoder.encode_ordinary(text)), "o200k_base / " + tiktoken.__version__


def build(root, selected, count, tokenizer):
    if linked(root) or not root.is_dir():
        raise ValueError("Invalid diagnostic directory")
    paths = sorted(p for p in root.iterdir() if not linked(p) and p.is_dir())
    if selected:
        paths = [p for p in paths if p.name in selected]
        if len(paths) != len(set(selected)):
            raise ValueError("Missing task")
    tasks, skipped = [], []
    for path in paths:
        try:
            task = audit_task(path, count)
        except (OSError, KeyError, TypeError, ValueError, AttributeError):
            skipped.append("invalid_task")
            continue
        if task["status"] == "running":
            skipped.append("running")
            continue
        tasks.append(task)
    if not tasks:
        raise ValueError("No finished tasks")
    by_status = {status: summary([t for t in tasks if t["status"] == status])
                 for status in sorted({t["status"] for t in tasks})}
    return dict(schema=1, tokenizer=tokenizer, tasks=tasks, skipped=skipped,
                by_status=by_status, all=summary(tasks), repairs={})


def write_reports(data, output):
    output.mkdir(parents=True, exist_ok=False)
    (output / "baseline.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8")
    (output / "baseline.md").write_text(render(data), encoding="utf-8")
    with (output / "tasks.csv").open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow("task status languages models seconds requests receipts input output first retry "
                        "unbatched submitted model_written archive fallback p95_s issues".split())
        for t in data["tasks"]:
            writer.writerow([t["id"], t["status"], " ".join(t["languages"]), " ".join(t["models"]),
                             t["seconds"], *(t["totals"][k] for k in ("requests", "receipts",
                             "input_tokens", "output_tokens")),
                             *(t["stages"][k]["requests"] for k in ("first", "retry", "unbatched")),
                             t["rows"]["submitted"], *(t["origins"][k] for k in
                             ("model", "archive", "source_fallback")), t["latency_p95_s"],
                             " ".join(sorted(t["issues"]))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True, help="translation_diagnostics directory")
    parser.add_argument("--output", type=Path, required=True, help="New, private output directory")
    parser.add_argument("--task", action="append", help="Exact ID, repeatable. Default scans all tasks.")
    parser.add_argument("--token-cache", type=Path, help="Local tiktoken cache. Omit for receipts only.")
    parser.add_argument("--repair-db", type=Path)
    parser.add_argument("--repair-job", action="append", default=[])
    args = parser.parse_args()
    if bool(args.repair_db) != bool(args.repair_job):
        parser.error("Supply both --repair-db and --repair-job")
    if any(not re.fullmatch(r"[\w-]{1,128}", job) for job in args.repair_job):
        parser.error("Invalid repair ID")
    if args.output.resolve().is_relative_to(args.root.resolve()) or args.output.exists():
        parser.error("Choose a new output directory outside the source")
    try:
        count, tokenizer = offline_counter(args.token_cache) if args.token_cache else (None, None)
        data = build(args.root, args.task, count, tokenizer)
        for job in args.repair_job:
            data["repairs"][job] = audit_repair(args.repair_db, job)
        write_reports(data, args.output)
    except (OSError, ImportError, ValueError, sqlite3.Error) as exc:
        parser.error(f"{type(exc).__name__}. Check task IDs, diagnostics, local vocabulary and database snapshot.")
    print(f"{len(data['tasks'])} tasks, {len(data['skipped'])} skipped. See baseline.md")
    if data["skipped"] or any(t["issues"] for t in data["tasks"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
