"""Read aggregate repair-job evidence from a local Remis task database."""

from collections import Counter
from contextlib import closing
from datetime import datetime
from pathlib import Path
import sqlite3


def audit_repair(db: Path, job_id: str) -> dict:
    """Summarize one completed repair job without exposing its text or payload."""
    path = db.resolve(strict=True)
    wal = path.with_name(path.name + "-wal")
    # Immutable SQLite avoids creating sidecar files, but ignores pending WAL data.
    try:
        wal_size = wal.stat().st_size
    except FileNotFoundError:
        wal_size = 0
    if wal_size:
        raise ValueError("The audit requires a database snapshot with no pending WAL.")

    uri = path.as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as connection:
        header = connection.execute(
            """
            SELECT started_at, finished_at, json_type(payload, '$.results'),
                   json_type(payload, '$.attempts')
            FROM background_tasks WHERE task_id = ?
            """,
            (job_id,),
        ).fetchone()
        if header is None:
            raise ValueError("Repair job was not found in the database.")
        start, finish, result_type, attempt_type = header
        if not start or not finish or (result_type, attempt_type) != ("array", "array"):
            raise ValueError("Repair job lacks timestamp or result evidence.")
        issues = connection.execute(
            """
            SELECT json_extract(result.value, '$.key'), json_extract(result.value, '$.status'),
                   json_extract(result.value, '$.file_name')
            FROM background_tasks AS task, json_each(task.payload, '$.results') AS result
            WHERE task.task_id = ?
            """,
            (job_id,),
        ).fetchall()
        attempts = connection.execute(
            """
            SELECT json_extract(attempt.value, '$.batch_number'),
                   json_extract(attempt.value, '$.attempt'),
                   json_extract(attempt.value, '$.status'),
                   json_extract(attempt.value, '$.reflections_generated')
            FROM background_tasks AS task, json_each(task.payload, '$.attempts') AS attempt
            WHERE task.task_id = ?
            """,
            (job_id,),
        ).fetchall()

    round_attempts = Counter(round_number for _, round_number, _, _ in attempts)
    round_reflections = Counter()
    for _, round_number, _, reflections in attempts:
        round_reflections[round_number] += reflections or 0

    start_time = datetime.fromisoformat(start.replace("Z", "+00:00"))
    finish_time = datetime.fromisoformat(finish.replace("Z", "+00:00"))
    return {
        "issues": len(issues),
        "unique_targets": len({(file, key) for key, _, file in issues if key}),
        "attempts": len(attempts),
        "reflections": sum(round_reflections.values()),
        "seconds": (finish_time - start_time).total_seconds(),
        "issue_statuses": dict(Counter(status or "unknown" for _, status, _ in issues)),
        "attempt_statuses": dict(Counter(status or "unknown" for _, _, status, _ in attempts)),
        "batches": len({batch for batch, _, _, _ in attempts if batch is not None}),
        "attempts_by_round": {str(number): count for number, count in round_attempts.items()},
        "reflections_by_round": {str(number): count for number, count in round_reflections.items()},
    }
