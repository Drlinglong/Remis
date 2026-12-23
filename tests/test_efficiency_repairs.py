from contextlib import closing
import json
import sqlite3

import pytest

from scripts.developer_tools.efficiency.repairs import audit_repair


@pytest.fixture
def repair_db(tmp_path):
    db = tmp_path / "repair ledger.sqlite"
    payload = {
        "results": [
            {"key": "concept_name:1", "status": "SUCCESS", "fixed_text": "discard this text"},
            {"key": "concept_name:1", "status": "FAILED"},
            {"key": "concept_name_desc:1", "status": "REVIEW"},
        ],
        "attempts": [
            {"batch_number": 1, "attempt": 1, "status": "completed", "reflections_generated": 0},
            {"batch_number": 1, "attempt": 2, "status": "completed", "reflections_generated": 2},
            {"batch_number": 2, "attempt": 1, "status": "failed", "reflections_generated": 0},
        ],
    }
    with closing(sqlite3.connect(db)) as connection:
        connection.execute(
            "CREATE TABLE background_tasks (task_id PRIMARY KEY, started_at, finished_at, payload)"
        )
        connection.executemany(
            "INSERT INTO background_tasks VALUES (?, ?, ?, ?)",
            [
                ("repair", "2026-12-21T16:49:17.500Z", "2026-12-21T16:49:21.750Z", json.dumps(payload)),
                ("other", None, None, "This unrelated payload is not JSON"),
            ],
        )
        connection.commit()
    return db


def test_audit_repair_summarizes_one_job_without_modifying_database(repair_db):
    before = repair_db.read_bytes()

    summary = audit_repair(repair_db, "repair")

    assert json.loads(json.dumps(summary)) == {
        "issues": 3,
        "unique_targets": 2,
        "attempts": 3,
        "reflections": 2,
        "seconds": 4.25,
        "issue_statuses": {"SUCCESS": 1, "FAILED": 1, "REVIEW": 1},
        "attempt_statuses": {"completed": 2, "failed": 1},
        "batches": 2,
        "attempts_by_round": {"1": 2, "2": 1},
        "reflections_by_round": {"1": 0, "2": 2},
    }
    assert repair_db.read_bytes() == before
    assert list(repair_db.parent.iterdir()) == [repair_db]


def test_audit_repair_rejects_a_missing_job(repair_db):
    with pytest.raises(ValueError, match="not found"):
        audit_repair(repair_db, "absent")


def test_audit_repair_rejects_uncheckpointed_wal(repair_db):
    wal = repair_db.with_name(repair_db.name + "-wal")
    wal.write_bytes(b"uncheckpointed snapshot")

    with pytest.raises(ValueError, match="pending WAL"):
        audit_repair(repair_db, "repair")

    assert wal.read_bytes() == b"uncheckpointed snapshot"
