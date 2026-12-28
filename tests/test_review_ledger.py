import json
import sqlite3
import subprocess
import sys

import pytest

from scripts.developer_tools.review_ledger import store


MODULE = "scripts.developer_tools.review_ledger"
FILE = "localization/港口_l_simp_chinese.yml"


def _report(**scope):
    return {
        "project": "Harbour",
        "locale": "zh-Hans",
        "revision": "r1",
        "reviewer": "Reader A",
        "entries": [{
            "file": FILE,
            "key": "harbour.cost",
            "occurrence": 1,
            "source": "Unless the port is closed, pay $COST$ gold.",
            "target": "只有港口关闭时才支付$COST$金。",
            "context": "Script checks the open state.",
            "findings": [{
                "category": "translation",
                "impact": "high",
                "reason": "The payment condition is inverted.",
                "suggestion": "港口未关闭时，支付$COST$金。",
            }],
        }],
        **scope,
    }


def _write_report(path, report):
    path.write_text(json.dumps(report, ensure_ascii=False), encoding="utf-8")
    return path


def _import(tmp_path, report):
    db = tmp_path / "review.sqlite"
    path = _write_report(tmp_path / "input.json", report)
    store.import_report(db, store.load_report(path))
    return db


def _rows(db):
    return store.report_rows(db, "Harbour", "zh-Hans")


def _cli(db, *args):
    return subprocess.run(
        [sys.executable, "-m", MODULE, "--db", str(db), *map(str, args)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


def test_cli_import_decide_report_round_trip(tmp_path):
    path = _write_report(tmp_path / "input.json", _report())
    original = path.read_bytes()
    db = tmp_path / "review.sqlite"

    imported = _cli(db, "import", path)
    assert imported.returncode == 0, imported.stderr
    (row,) = _rows(db)
    verdict = _cli(db, "decide", row["id"], "accepted", "--reason", "已核对脚本")
    assert verdict.returncode == 0, verdict.stderr

    report = _cli(db, "report", "Harbour", "zh-Hans")
    assert report.returncode == 0, report.stderr
    assert "harbour.cost" in report.stdout
    assert "已核对脚本" in report.stdout
    assert path.read_bytes() == original


def test_replay_and_multiple_reviewers_keep_one_finding_and_auditable_origins(tmp_path):
    original = _report()
    db = _import(tmp_path, original)
    (first,) = _rows(db)
    store.decide(db, first["id"], "deferred", "Check script")

    other = _report(reviewer="Reader B")
    _import(tmp_path, other)
    _import(tmp_path, original)
    _import(tmp_path, other)

    (row,) = _rows(db)
    assert row["id"] == first["id"]
    assert row["status"] == "deferred"
    assert row["reviewer"] == "Reader B"
    assert [(origin["reviewer"], origin["revision"]) for origin in row["origins"]] == [
        ("Reader A", "r1"), ("Reader B", "r1"),
    ]
    assert len(row["decision_history"]) == 1
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT count(*) FROM snapshots").fetchone() == (1,)


def test_different_suggestion_with_same_evidence_requires_a_new_decision(tmp_path):
    original = _report()
    db = _import(tmp_path, original)
    (first,) = _rows(db)
    store.decide(db, first["id"], "accepted", "Approved the original wording.")

    revision = _report(reviewer="Reader B")
    revision["entries"][0]["findings"][0]["suggestion"] = "Alternative wording."
    _import(tmp_path, revision)
    _import(tmp_path, original)

    (row,) = _rows(db)
    assert row["id"] == first["id"]
    assert row["suggestion"] == "Alternative wording."
    assert row["status"] == "pending"
    assert row["stale"] is False
    assert row["decision_history"][0]["suggestion"] == first["suggestion"]
    assert row["decision_history"][0]["current"] is False


@pytest.mark.parametrize(("field", "new_value"), [("source", "Updated"), ("target", ""), ("context", "Updated")])
def test_changed_evidence_reopens_even_without_new_findings(tmp_path, field, new_value):
    original = _report()
    db = _import(tmp_path, original)
    (first,) = _rows(db)
    store.decide(db, first["id"], "accepted", "Confirmed in the first revision.")

    current = _report(revision="r2", reviewer="Reader B")
    current["entries"][0][field] = new_value
    current["entries"][0]["findings"] = []
    _import(tmp_path, current)
    _import(tmp_path, original)

    (row,) = _rows(db)
    assert row["id"] == first["id"]
    assert row[field] == new_value
    assert row[f"observed_{field}"] == original["entries"][0][field]
    assert row["revision"] == "r2"
    assert row["observation_revision"] == "r1"
    assert row["stale"] is True
    assert row["status"] == "pending"
    assert row["decision_reason"] == ""
    assert [(decision["status"], decision["reason"], decision["current"]) for decision in row["decision_history"]] == [
        ("accepted", "Confirmed in the first revision.", False),
    ]

    refreshed = _report(revision="r2", reviewer="Reader B")
    refreshed["entries"][0][field] = new_value
    _import(tmp_path, refreshed)
    (row,) = _rows(db)
    assert row["id"] == first["id"]
    assert row["stale"] is False
    assert row["status"] == "pending"
    store.decide(db, row["id"], "dismissed", "Confirmed at the new revision.")
    assert _rows(db)[0]["status"] == "dismissed"


def test_same_revision_update_and_known_evidence_replay(tmp_path):
    original = _report()
    db = _import(tmp_path, original)
    (first,) = _rows(db)
    store.decide(db, first["id"], "accepted", "Original evidence.")
    update = _report()
    update["entries"][0]["target"] = "港口未关闭时，支付$COST$金。"
    _import(tmp_path, update)
    _import(tmp_path, original)

    (row,) = _rows(db)
    assert row["target"] == update["entries"][0]["target"]
    assert row["status"] == "pending"
    assert row["stale"] is False

    _import(tmp_path, _report(revision="revert"))
    (row,) = _rows(db)
    assert row["target"] == original["entries"][0]["target"]
    assert row["status"] == "pending"
    assert row["stale"] is False
    with sqlite3.connect(db) as connection:
        assert connection.execute("SELECT count(*) FROM snapshots").fetchone() == (2,)


def test_unique_identity_includes_occurrence_category_reason_and_scope(tmp_path):
    report = _report()
    first = report["entries"][0]
    report["entries"].append({**first, "occurrence": 2})
    first["findings"].extend([
        {**first["findings"][0], "category": "upstream"},
        {**first["findings"][0], "reason": "No cost."},
    ])
    # The second occurrence uses the same finding list and receives its own records.
    db = _import(tmp_path, report)
    _import(tmp_path, _report(locale="fr"))
    _import(tmp_path, _report(project="Another project"))

    assert len({row["id"] for row in _rows(db)}) == 6
    assert len(store.report_rows(db, "Harbour", "fr")) == 1
    assert len(store.report_rows(db, "Another project", "zh-Hans")) == 1
    assert store.report_rows(db, "Unseen", "zh-Hans") == []


def test_invalid_report_is_rejected_before_creating_or_mutating_the_ledger(tmp_path):
    report = _report()
    invalid = _report()["entries"][0]
    invalid["occurrence"] = True
    report["entries"].append(invalid)
    path = _write_report(tmp_path / "bad.json", report)

    missing_db = tmp_path / "absent.sqlite"
    failure = _cli(missing_db, "import", path)
    assert failure.returncode == 1
    assert "occurrence" in failure.stderr
    assert not missing_db.exists()

    db = _import(tmp_path, _report())
    before = _rows(db)
    failure = _cli(db, "import", path)
    assert failure.returncode == 1
    assert _rows(db) == before


def test_same_input_cannot_report_conflicting_versions_at_one_location(tmp_path):
    report = _report()
    report["entries"].append({**report["entries"][0], "target": "different"})
    path = _write_report(tmp_path / "conflict.json", report)
    with pytest.raises(store.LedgerError, match="conflicting evidence"):
        store.load_report(path)


def test_foreign_database_and_authorized_source_report_stay_intact(tmp_path):
    path = _write_report(tmp_path / "input.json", _report())
    original_report = path.read_bytes()
    db = tmp_path / "foreign.sqlite"
    with sqlite3.connect(db) as connection:
        connection.execute("CREATE TABLE project_data (private TEXT)")
    original_db = db.read_bytes()

    for args in (("import", path), ("decide", 1, "accepted", "--reason", "Test"), ("report", "Harbour", "zh-Hans")):
        failure = _cli(db, *args)
        assert failure.returncode == 1
        assert "database outside the review ledger" in failure.stderr
    assert db.read_bytes() == original_db

    failure = _cli(path, "import", path)
    assert failure.returncode == 1
    assert path.read_bytes() == original_report


def test_report_and_decide_do_not_create_a_missing_database(tmp_path):
    db = tmp_path / "missing.sqlite"
    assert _cli(db, "decide", 1, "accepted", "--reason", "Test").returncode == 1
    assert _cli(db, "report", "Harbour", "zh-Hans").returncode == 1
    assert not db.exists()
