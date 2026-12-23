"""Offline audit integration tests using synthetic diagnostic streams only."""
import json

import pytest

from scripts.developer_tools.efficiency.__main__ import build, write_reports, offline_counter
from scripts.developer_tools.efficiency.records import audit_task, summary

PRIVATE = "private_sample_do_not_export"


def make_task(root, name="demo", status="completed"):
    folder = root / name
    folder.mkdir(parents=True)
    meta = dict(id=name, status=status, started_at="2026-01-02T01:00:00Z", ended_at="2026-01-02T01:00:04Z")
    (folder / "task.json").write_text(json.dumps(meta), encoding="utf-8")
    body = dict(prompt=f'--- INPUT LIST ---\n1. "{PRIVATE}"\n--- END OF INPUT LIST ---')
    for rid, attempt in [("a", 1), ("b", 2), ("c", None)]:
        batch = dict(attempt=attempt, target_language="zh-CN") if attempt else None
        for stream, event, fields in [
            ("events", "provider_request", {}),
            ("events", "provider_response", dict(elapsed_seconds=0.25)),
            ("payloads", "provider_request", dict(body=body)),
            ("payloads", "provider_response", dict(body=body)),
            ("usage", "provider_usage", dict(input_tokens=30, output_tokens=5, reasoning_tokens=2,
                                            cached_input_tokens=7, usage_reported=True)),
        ]:
            append(folder, stream, dict(event=event, batch=batch, data=dict(request_id=rid, **fields)))
    append(folder, "texts", dict(event="batch_result", data=dict(sources=[PRIVATE], parsed_translations=["文"])))
    append(folder, "texts", dict(event="entries_written", data=dict(entries=[
        {"origin": "model"}, {"origin": "archive"}])))
    return folder


def append(folder, stream, item):
    with (folder / (stream + ".jsonl")).open("a", encoding="utf-8") as f:
        f.write(json.dumps(item) + "\n")


def test_complete_independent_of_failure_and_no_raw_data(tmp_path):
    root = tmp_path / "inputs"
    make_task(root)
    make_task(root, "other", "failed")
    data = build(root, None, len, "test characters")
    assert data["all"]["totals"]["requests"] == 6
    done = data["by_status"]["completed"]
    assert done["totals"]["input_tokens"] == 90
    assert done["stages"]["retry"]["output_tokens"] == 5
    assert done["totals"]["cached_input_tokens"] == 21
    assert done["prompts"]["source_rows"] == 1
    assert done["normalized_rows"] == 1
    assert done["per_1000_model_rows"]["input_tokens"] == 90000
    assert data["tasks"][0]["latency_p95_s"] == 0.25
    out = tmp_path / "result"
    write_reports(data, out)
    for path in out.iterdir():
        assert PRIVATE not in path.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_reports(data, out)
    assert build(root, ["demo"], None, None)["all"]["prompts"] is None
    with pytest.raises(ValueError):
        build(root, ["../hidden"], None, None)


def test_incomplete_duplicate_and_malformed_receipts(tmp_path):
    folder = make_task(tmp_path)
    f = folder / "usage.jsonl"
    lines = f.read_text(encoding="utf-8").splitlines()
    f.write_text(lines[1] + "\n" + lines[1] + "\n{", encoding="utf-8")
    t = audit_task(folder)
    assert t["totals"]["input_tokens"] == 30
    assert t["totals"]["receipts"] == 1
    assert t["issues"] == {"duplicate_usage_usage": 1, "missing_usage": 2, "invalid_usage": 1}
    assert summary([t])["per_1000_model_rows"] is None


def test_invalid_token_cache_is_not_downloaded(tmp_path):
    with pytest.raises(FileNotFoundError):
        offline_counter(tmp_path)


def test_missing_payloads_preserve_receipts(tmp_path):
    folder = make_task(tmp_path)
    (folder / "payloads.jsonl").rename(folder / "absent")
    task = audit_task(folder, len)
    assert task["issues"]["missing_payloads"] == 1
    assert task["issues"]["unparsed_first_prompt"] == 1
    assert task["totals"]["receipts"] == 3
    assert task["totals"]["input_tokens"] == 90


def test_retry_cache_and_output_are_not_double_counted(tmp_path):
    task = audit_task(make_task(tmp_path))
    assert task["stages"]["retry"]["cached_input_tokens"] == 7
    assert task["totals"]["output_tokens"] == 15
    assert task["totals"]["reasoning_tokens"] == 6
    assert task["totals"]["input_tokens"] == 90
    assert task["unbatched"]["unclassified"]["requests"] == 1


def test_first_attempt_of_split_child_is_retry_not_new_input(tmp_path):
    folder = make_task(tmp_path)
    for stream, event, data in [
        ("events", "provider_request", {}),
        ("events", "provider_response", {"elapsed_seconds": 0.5}),
        ("payloads", "provider_request", {"body": {"prompt": "child"}}),
        ("usage", "provider_usage", {"input_tokens": 9, "output_tokens": 2, "usage_reported": True}),
    ]:
        append(folder, stream, dict(event=event, batch=dict(attempt=1, split_depth=1),
                                    data=dict(request_id="child", **data)))
    result = audit_task(folder, len)
    assert result["seconds"] == 4
    assert result["stages"]["first"]["requests"] == 1
    assert result["stages"]["retry"]["requests"] == 2
    assert result["stages"]["retry"]["input_tokens"] == 39
