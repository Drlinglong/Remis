import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from datetime import datetime, timezone
from threading import Barrier

import pytest

from scripts.core.services.review_receipts import ReviewReceipts, ReviewStorageError


def _finding(**changes):
    return {
        "category": "translation",
        "impact": "high",
        "reason": "The payment condition was reversed.",
        "suggestion": "Correct the condition.",
        "replacement": "若港口开放，则支付$GOLD$金。",
    } | changes


def _entry(**changes):
    return {
        "key": "harbour.cost",
        "occurrence": 1,
        "source": "Pay $GOLD$ gold unless the port is closed.",
        "target": '只有#bold 港口关闭#!才付款。\\n"确认"',
        "context": "Opening the harbour is a separate option.",
        "fingerprint": ".".join(("a" * 64, "b" * 64, "c" * 64)),
        "findings": [_finding()],
    } | changes


def test_read_only_empty_and_clean_receipts_do_not_store_text(tmp_path):
    path = tmp_path / "data" / "receipts.sqlite"
    store = ReviewReceipts(path)
    assert store.read("project", "file") == {"receipts": [], "findings": []}
    assert store.history("project", "file") == []
    assert not path.exists()

    clean = _entry(findings=[])
    store.record("project", "file", "Reviewer", [clean])
    assert ReviewReceipts(path).read("project", "file") == {
        "receipts": [{
            "key": clean["key"], "occurrence": 1, "fingerprint": clean["fingerprint"], "reviewer": "Reviewer",
        }],
        "findings": [],
    }
    with closing(sqlite3.connect(path)) as db:
        assert db.execute("SELECT count(*) FROM review_evidence").fetchone() == (0,)
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []


def test_exact_proposals_merge_and_different_changes_preserve_decisions(tmp_path):
    store = ReviewReceipts(tmp_path / "receipts.sqlite")
    entry = _entry()
    store.record("project", "file", "Reviewer A", [entry])
    (original,) = store.read("project", "file")["findings"]
    store.decide("project", "file", [original["id"]], "accepted", "Matched the script", "Maintainer")
    store.record("project", "file", "Reviewer B", [entry])
    store.record("project", "file", "Reviewer B", [entry, entry])
    store.record("project", "file", "Reviewer A", [entry])
    store.record("project", "file", "Reviewer B", [_entry(findings=[
        _finding(replacement=""), _finding(replacement=None),
    ])])

    state = store.read("project", "file")
    assert len(state["receipts"]) == 1
    assert state["receipts"][0]["reviewer"] == "Reviewer B"
    original, blank, absent = state["findings"]
    assert original["reviewer"] == "Reviewer A"
    assert original["reviewers"] == ["Reviewer A", "Reviewer B"]
    assert original["status"] == "accepted"
    assert original["decision_reason"] == "Matched the script"
    assert original["source"] == entry["source"]
    assert original["target"] == entry["target"]
    assert original["context"] == entry["context"]
    assert blank["replacement"] == ""
    assert absent["replacement"] is None
    assert blank["status"] == absent["status"] == "pending"
    assert len({original["id"], blank["id"], absent["id"]}) == 3


def test_reviewed_reversion_is_current_and_each_version_keeps_findings(tmp_path):
    store = ReviewReceipts(tmp_path / "receipts.sqlite")
    original = _entry()
    changed = _entry(fingerprint="updated", target="改后文案")
    store.record("project", "file", "A", [original, _entry(occurrence=2, findings=[])])
    store.record("project", "file", "B", [changed])
    current = store.read("project", "file")
    assert [(row["occurrence"], row["fingerprint"]) for row in current["receipts"]] == [
        (1, "updated"), (2, original["fingerprint"]),
    ]
    store.record("project", "file", "A", [original])
    reverted = store.read("project", "file")
    assert reverted["receipts"][0]["fingerprint"] == original["fingerprint"]
    assert [(row["fingerprint"], row["target"]) for row in reverted["findings"]] == [
        (original["fingerprint"], original["target"]), ("updated", changed["target"]),
    ]


def test_scoped_decisions_are_atomic_and_keep_actor_and_time(tmp_path):
    store = ReviewReceipts(tmp_path / "receipts.sqlite")
    store.record("project", "file", "Reviewer", [_entry(), _entry(occurrence=2)])
    store.record("other-project", "file", "Reviewer", [_entry()])
    store.record("project", "other-file", "Reviewer", [_entry()])
    first, second = [row["id"] for row in store.read("project", "file")["findings"]]
    for project, file in [("other-project", "file"), ("project", "other-file")]:
        (other,) = store.read(project, file)["findings"]
        with pytest.raises(ValueError, match="project and file"):
            store.decide("project", "file", [first, other["id"]], "dismissed", "Reason", "Actor")
        assert store.history("project", "file") == []
        assert store.history(project, file) == []

    store.decide("project", "file", [first, first, second], "accepted", "Reason", "Maintainer A")
    store.decide("project", "file", [first, second], "accepted", "Reason", "Maintainer A")
    store.decide("project", "file", [second], "applied", "Re-read file", "Maintainer B")
    decisions = store.history("project", "file")
    assert [(row["finding_id"], row["status"], row["actor"]) for row in decisions] == [
        (first, "accepted", "Maintainer A"), (second, "accepted", "Maintainer A"),
        (second, "applied", "Maintainer B"),
    ]
    for decision in decisions:
        assert datetime.fromisoformat(decision["decided_at"].replace("Z", "+00:00")).tzinfo == timezone.utc
    assert [row["status"] for row in store.read("project", "file")["findings"]] == ["accepted", "applied"]
    store.decide("project", "file", [first], "deferred", "", "Maintainer A")
    assert store.history("project", "file")[-1]["reason"] == ""


def test_record_rolls_back_all_entries_when_storage_fails(tmp_path):
    path = tmp_path / "receipts.sqlite"
    store = ReviewReceipts(path)
    store.record("project", "file", "Reviewer", [_entry(findings=[])])
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(
            """CREATE TRIGGER refuse_review_finding BEFORE INSERT ON review_findings
            BEGIN SELECT RAISE(ABORT, 'forced failure'); END"""
        )
    with pytest.raises(ReviewStorageError, match="cannot access"):
        store.record("project", "file", "Reviewer", [_entry(occurrence=2, findings=[]), _entry(occurrence=3)])
    assert [row["occurrence"] for row in store.read("project", "file")["receipts"]] == [1]


@pytest.mark.parametrize("unrelated_schema", ["VACUUM", "CREATE TABLE other_data (payload TEXT)"])
def test_unrelated_database_is_rejected_without_mutation(tmp_path, unrelated_schema):
    path = tmp_path / "unrelated.sqlite"
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(unrelated_schema)
    original = path.read_bytes()
    store = ReviewReceipts(path)

    with pytest.raises(ValueError, match="does not belong"):
        store.read("project", "file")
    with pytest.raises(ValueError, match="does not belong"):
        store.record("project", "file", "Reviewer", [_entry()])
    assert path.read_bytes() == original


def test_invalid_reviews_are_rejected_before_writing(tmp_path):
    path = tmp_path / "receipts.sqlite"
    store = ReviewReceipts(path)
    for bad_entry in (
        _entry(occurrence=True), _entry(fingerprint="different"),
        _entry(findings=[_finding(category="made-up")]), _entry(target="\ud800"),
    ):
        with pytest.raises(ValueError):
            store.record("project", "file", "Reviewer", [_entry(), bad_entry])
    assert not path.exists()


def test_concurrent_reporters_create_one_finding_and_keep_both_sources(tmp_path):
    path = tmp_path / "receipts.sqlite"
    start = Barrier(2)

    def record(reviewer):
        start.wait(timeout=10)
        ReviewReceipts(path).record("project", "file", reviewer, [_entry()])

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(record, "Reviewer A")
        second = pool.submit(record, "Reviewer B")
        first.result(timeout=15)
        second.result(timeout=15)
    state = ReviewReceipts(path).read("project", "file")
    assert len(state["receipts"]) == 1
    (finding,) = state["findings"]
    assert set(finding["reviewers"]) == {"Reviewer A", "Reviewer B"}
