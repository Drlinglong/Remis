"""Synthetic coverage for the maintainer CLI, quota policy, and durable audit state."""

import json
from pathlib import Path

import pytest

from scripts.developer_tools import completed_project_audit as cli
from scripts.developer_tools import completed_project_audit_store as audit


IDENTITY = {"project_id": "test-project", "job_id": "test-run", "version": "v1", "audit_id": "round-1"}
SETTINGS = {"released_percent": "5", "flagged_percent": "25", "released_minimum": 60, "batch_size": 20}


def population(released, flagged):
    return {
        **IDENTITY,
        "scope": {"basis": "synthetic_fixture"},
        "entries": [
            {
                "target_language": "zh-CN",
                "file": "synthetic.yml",
                "key": f"{group}.{index}",
                "line_number": index + 1,
                "source": "Increase by $COUNT$\\n[Character.GetName]",
                "translation": "减少 $COUNT$\\n[Character.GetName]",
                "stratum": group,
                "system_marks": [{"code": "token_mismatch", "status": "detected"}] if group == "flagged" else [],
            }
            for group, size in (("released", released), ("flagged", flagged))
            for index in range(size)
        ],
    }


@pytest.mark.parametrize(
    "sizes, quota, capped",
    [
        ((0, 0), (0, 0), (False, False)),
        ((1, 0), (1, 0), (False, False)),
        ((0, 5), (0, 2), (False, False)),
        ((60, 4), (60, 1), (False, False)),
        ((1201, 2000), (61, 500), (False, False)),
        ((15000, 2500), (500, 500), (True, True)),
        ((15000, 4), (500, 1), (True, False)),
    ],
)
def test_quota_without_replacement(sizes, quota, capped):
    entries = list(audit.validated_entries(population(*sizes)["entries"]))
    selected, strata = audit.plan_sample(entries, "seed", SETTINGS)
    assert len({sample_id for sample_id, _ in selected}) == len(selected) == sum(quota)
    for group, size, count, cap in zip(audit.STRATA, sizes, quota, capped):
        assert strata[group]["population"] == size
        assert strata[group]["sampled"] == count
        assert strata[group]["cap_applied"] == cap
        assert strata[group]["sampling_rate"] == (count / size if size else None)
    assert audit.plan_sample(entries[::-1], "seed", SETTINGS) == (selected, strata)


def test_configurable_percentages_and_floor_keep_hard_cap():
    rows = list(audit.validated_entries(population(1000, 20)["entries"]))
    settings = {**SETTINGS, "released_percent": "0", "released_minimum": 900, "flagged_percent": "5.01"}
    _, stats = audit.plan_sample(rows, "seed", settings)
    assert stats["released"]["sampled"] == 500
    assert stats["released"]["cap_applied"]
    assert stats["flagged"]["sampled"] == 2


def response(packet, results, reviewer="reviewer-1"):
    return {**{k: packet[k] for k in ("project_id", "audit_id", "snapshot", "batch")},
            "reviewer": reviewer, "results": results}


def verdict(entry, outcome="no_issue"):
    return {"id": entry["id"], "outcome": outcome, "reason": "Reviewed the source and translation",
            "findings": [{"category": "semantic", "reason": "Increase became decrease"}]
            if outcome == "confirmed_issue" else []}


def test_replay_and_multi_batch_review(tmp_path):
    path = tmp_path / "audit.sqlite3"
    snapshot = population(3, 0)
    settings = {**SETTINGS, "batch_size": 2}
    audit.freeze(path, IDENTITY, snapshot, settings)
    first = audit.pending(path, 1)
    second = audit.pending(path, 2)
    assert "system_marks" not in first["entries"][0]
    assert "stratum" not in first["entries"][0]
    assert "$COUNT$\\n[Character.GetName]" in first["entries"][0]["source"]
    bad, remaining = first["entries"]
    payload = response(first, [verdict(bad, "confirmed_issue")])
    assert audit.record_reviews(path, payload) == 1
    assert audit.record_reviews(path, payload) == 0
    with pytest.raises(ValueError, match="Conflicting"):
        audit.record_reviews(path, response(first, [verdict(remaining), verdict(bad)]))
    assert audit.pending(path, 1)["entries"] == [remaining]  # Failed batch rolled back.
    with pytest.raises(ValueError, match="outside"):
        audit.record_reviews(path, response(first, [verdict(second["entries"][0])]))
    with pytest.raises(ValueError, match="Duplicate"):
        audit.record_reviews(path, response(first, [verdict(remaining), verdict(remaining)]))
    audit.record_reviews(path, response(first, [verdict(remaining, "reasonable_variation")]))
    audit.record_reviews(path, response(second, [verdict(second["entries"][0], "undetermined")], "reviewer-2"))
    snapshot["entries"].reverse()
    audit.freeze(path, IDENTITY, snapshot, settings)
    assert audit.pending(path, 1)["entries"] == []
    assert audit.pending(path, 2)["entries"] == []
    summary = audit.report(path, include_findings=True)
    assert summary["strata"]["released"] == {
        "population": 3, "sampled": 3, "sampling_rate": 1, "requested_percent": "5",
        "requested_count": 60, "cap_applied": False, "cap": 500, "reviewed": 3,
        "confirmed_issue": 1, "confirmed_semantic": 1, "reasonable_variation": 1,
        "undetermined": 1, "no_issue": 0, "pending": 0,
    }
    issue = next(row for row in summary["evidence"] if row["id"] == bad["id"])
    assert issue["source"] == bad["source"]
    assert issue["translation"] == bad["translation"]
    assert issue["assessment"]["findings"] == payload["results"][0]["findings"]
    assert issue["file"] == "synthetic.yml"
    assert summary["version"] == "v1"
    snapshot["entries"][0]["translation"] = "changed"
    with pytest.raises(ValueError, match="different inputs"):
        audit.freeze(path, IDENTITY, snapshot, settings)
    assert audit.report(path)["strata"]["released"]["reviewed"] == 3


def test_invalid_snapshot_never_creates_audit(tmp_path):
    snapshot = population(1, 1)
    path = tmp_path / "audit.sqlite3"
    snapshot["entries"].append(dict(snapshot["entries"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        audit.freeze(path, IDENTITY, snapshot, SETTINGS)
    with pytest.raises(ValueError, match="version"):
        audit.freeze(path, {**IDENTITY, "version": "v2"}, snapshot, SETTINGS)
    assert not path.exists()


def test_snapshot_marks_must_support_stratum(tmp_path):
    snapshot = population(1, 1)
    path = tmp_path / "audit.sqlite3"
    flagged = snapshot["entries"][1]
    flagged["system_marks"][0]["status"] = "fixed"
    with pytest.raises(ValueError, match="stratum disagree"):
        audit.freeze(path, IDENTITY, snapshot, SETTINGS)
    flagged["stratum"] = "released"
    flagged["system_marks"][0]["active"] = True
    with pytest.raises(ValueError, match="stratum disagree"):
        audit.freeze(path, IDENTITY, snapshot, SETTINGS)
    flagged["system_marks"][0]["active"] = False
    audit.freeze(path, IDENTITY, snapshot, SETTINGS)
    assert audit.report(path)["strata"]["released"]["population"] == 2


def test_offline_cli_keeps_work_and_evidence_in_private_directory(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "private_root", lambda: tmp_path)
    snapshot = tmp_path / "snapshot.json"
    snapshot.write_text(json.dumps(population(1, 1), ensure_ascii=False), encoding="utf-8")
    identity = ["--project", IDENTITY["project_id"], "--audit-id", IDENTITY["audit_id"]]
    assert cli.main(["start", *identity, "--job", "test-run", "--version", "v1", "--snapshot", str(snapshot)]) == 0
    assert json.loads(capsys.readouterr().out)["strata"]["flagged"]["population"] == 1
    assert cli.main(["pending", *identity, "--batch", "1"]) == 0
    packet = cli.read_json(tmp_path, Path(json.loads(capsys.readouterr().out)["private_file"]))
    outcome = response(packet, [verdict(row, "confirmed_issue") for row in packet["entries"]])
    path = tmp_path / "review.json"
    path.write_text(json.dumps(outcome), encoding="utf-8")
    assert cli.main(["record", *identity, "--results", str(path)]) == 0
    assert json.loads(capsys.readouterr().out) == {"added": 2}
    assert cli.main(["evidence", *identity]) == 0
    evidence = cli.read_json(tmp_path, Path(json.loads(capsys.readouterr().out)["private_file"]))
    assert len(evidence["evidence"]) == 2
    git = tmp_path / "tracked" / ".git"
    git.mkdir(parents=True)
    with pytest.raises(ValueError, match="outside Git"):
        cli.require_private_path(tmp_path, git.parent / "review.json")
