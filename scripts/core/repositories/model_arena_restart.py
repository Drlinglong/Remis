"""Recover persisted Arena results before the backend admits new tasks."""

import sqlite3
from contextlib import closing


def recover_interrupted_arena_runs(db_path: str) -> None:
    """Keep completed contestants and make interrupted work explicitly retryable."""
    with closing(sqlite3.connect(db_path, timeout=10)) as connection, connection:
        connection.execute("BEGIN IMMEDIATE")
        connection.execute("""
            UPDATE model_arena_contestants
            SET status = 'failed', failure_code = 'arena_interrupted_by_restart'
            WHERE status NOT IN ('completed', 'failed')
              AND run_id IN (SELECT run_id FROM model_arena_runs WHERE status IN ('queued', 'running'))
        """)
        connection.execute("""
            UPDATE model_arena_runs
            SET status = CASE
                WHEN NOT EXISTS (
                    SELECT 1 FROM model_arena_contestants
                    WHERE run_id = model_arena_runs.run_id AND status = 'completed'
                ) THEN 'failed'
                WHEN EXISTS (
                    SELECT 1 FROM model_arena_contestants
                    WHERE run_id = model_arena_runs.run_id AND status = 'failed'
                ) THEN 'partial_failed'
                ELSE 'voting'
            END
            WHERE status IN ('queued', 'running')
        """)
