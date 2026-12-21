from hashlib import sha256
from io import BytesIO
import json

import pytest

from scripts.developer_tools import completed_project_audit_source as source


PROJECT = "project-42"
JOB = "task_completed"
JOB_ROUTE = f"/api/agent/jobs/{JOB}"
PROJECT_ROUTE = f"/api/agent/projects/{PROJECT}/status"
VALIDATION_ROUTE = JOB_ROUTE + "/validation"
SOURCE_FILE = "Localization/en.csv"


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def resource_package(tmp_path, lang="zh-CN", locale="zh", *, rows=None):
    root = tmp_path / f"{locale}-pak-{sha256(JOB.encode('utf-8')).hexdigest()[:12]}"
    relative = f"{lang}/Localization/{locale}.csv"
    target = root / relative
    target.parent.mkdir(parents=True)
    rows = rows if rows is not None else [
        ("blank", "Original", "", False),
        ("open", "Use $COUNT$\\nthen [Run]", '使用 $COUNT$\\n"[Run]"', False),
        ("fixed", "Earlier source", "修复后", False),
        ("review", "Preserved source", "保持", True),
        ("accepted", "Version difference", "合理变化", False),
        ("ignored", "Ignored report", "忽略", False),
    ]
    lines = []
    for key, _, translation, _ in rows:
        quoted = translation.replace('"', '""')
        lines.append(f'{key},"{quoted}"\n')
    target.write_text("".join(lines), encoding="utf-8")
    manifest = target.parent.parent / source.MANIFEST
    write_json(manifest, {
        "schema_version": 1, "game_id": "probably_stolen", "source_mod_id": "test.mod",
        "files": {f"Localization/{locale}.csv": {
            "source_path": SOURCE_FILE, "language": lang, "source_hash": "0" * 64,
            "entries": [{"key": key, "source": original, "needs_review": review} for key, original, _, review in rows],
        }},
    })
    write_workshop(root, [])
    return root, target, relative, manifest


def write_workshop(root, items, **metadata):
    write_json(root / source.WORKSHOP_ISSUES, {
        "project_id": PROJECT, "issue_count": len(items), "issues": items, **metadata,
    })


def workshop_issue(target, relative, key, original, translation, *, lang="zh-CN", status="detected"):
    return {
        "file_name": relative, "file_path": str(target), "source_file": SOURCE_FILE, "key": key,
        "source_str": original, "target_str": translation, "target_lang": lang, "status": status,
        "project_id": PROJECT, "run_id": "", "source_version_id": None, "workflow": "initial",
        "error_code": "format_warning", "severity": "warning", "classification": "validation_failure",
    }


def projection_issue(file, key, code="format_warning", status="detected"):
    return {"file_name": str(file), "key": key, "code": code, "status": status}


def agent_payload(roots, active, *, total=None):
    count = len(active) if total is None else total
    return {
        JOB_ROUTE: {"job_id": JOB, "project_id": PROJECT, "status": "completed", "kind": "translation",
                    "output_paths": [str(root) for root in roots]},
        PROJECT_ROUTE: {"project_id": PROJECT, "game_id": "probably_stolen", "source_path": "unused"},
        VALIDATION_ROUTE: {"job_id": JOB, "project_id": PROJECT, "items": active,
                           "summary": {"total": count, "truncated": count > len(active)}},
    }


def test_uses_captured_source_and_exact_disk_translation_without_writeback(tmp_path):
    root, target, relative, _ = resource_package(tmp_path)
    write_workshop(root, [
        workshop_issue(target, relative, "open", "Use $COUNT$\\nthen [Run]", '使用 $COUNT$\\n"[Run]"'),
        workshop_issue(target, relative, "fixed", "Earlier source", "prior issue data", status="fixed"),
        workshop_issue(target, relative, "accepted", "Version difference", "合理变化", status="accepted_reasonable"),
        workshop_issue(target, relative, "ignored", "Ignored report", "忽略", status="ignored"),
    ])
    active = [projection_issue(relative, "open"), projection_issue(relative, "accepted", status="accepted_reasonable"),
              projection_issue(target, "review", "source_changed_review_required", "needs_review")]
    responses = agent_payload([root], active)
    before = {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}
    routes = []

    def get(route):
        routes.append(route)
        return responses[route]

    snapshot = source.snapshot_from_agent(get, PROJECT, JOB, JOB)
    assert routes == [JOB_ROUTE, PROJECT_ROUTE, VALIDATION_ROUTE]
    assert snapshot["scope"]["version_kind"] == "translation_run_id"
    entries = {entry["key"]: entry for entry in snapshot["entries"]}
    assert entries["open"]["source"] == "Use $COUNT$\\nthen [Run]"
    assert entries["open"]["translation"] == '使用 $COUNT$\\n"[Run]"'
    assert entries["open"]["line_number"] == 2
    assert entries["open"]["system_marks"][0]["severity"] == "warning"
    assert entries["blank"]["stratum"] == "released"
    assert entries["blank"]["translation"] == ""
    assert entries["fixed"]["stratum"] == "released"
    assert entries["fixed"]["translation"] == "修复后"
    assert entries["fixed"]["system_marks"][0]["status"] == "fixed"
    assert entries["ignored"]["stratum"] == "released"
    assert entries["accepted"]["stratum"] == "flagged"
    assert entries["review"]["system_marks"][0]["origin"] == "resource_manifest"
    assert {path: path.read_bytes() for path in root.rglob("*") if path.is_file()} == before


def test_distinguishes_same_keys_in_separate_language_roots(tmp_path):
    rows = [("same_key", "Original", "candidate", False)]
    fr, target, relative, _ = resource_package(tmp_path, "fr", "fr", rows=rows)
    de, _, _, _ = resource_package(tmp_path, "de", "de", rows=rows)
    write_workshop(fr, [workshop_issue(target, relative, "same_key", "Original", "candidate", lang="fr")])
    responses = agent_payload([de, fr], [projection_issue(target, "same_key")])
    entries = source.snapshot_from_agent(responses.__getitem__, PROJECT, JOB, JOB)["entries"]
    assert {entry["target_language"]: entry["stratum"] for entry in entries} == {"fr": "flagged", "de": "released"}
    assert len({entry["file"] for entry in entries}) == 2


def test_complete_sidecar_covers_more_than_public_validation_limit(tmp_path):
    rows = [(f"key{number}", "source", "candidate", False) for number in range(105)]
    root, target, relative, _ = resource_package(tmp_path, rows=rows)
    active = [projection_issue(relative, key) for key, *_ in rows[:100]]
    issues = [workshop_issue(target, relative, key, original, translation) for key, original, translation, _ in rows]
    write_workshop(root, issues)
    responses = agent_payload([root], active, total=len(issues))
    entries = source.snapshot_from_agent(responses.__getitem__, PROJECT, JOB, JOB)["entries"]
    assert len(entries) == 105
    assert {entry["stratum"] for entry in entries} == {"flagged"}


@pytest.mark.parametrize("changes,version,error", [
    ({"status": "running"}, JOB, "completed"),
    ({"status": "partial_failed"}, JOB, "completed"),
    ({"kind": "dry_run"}, JOB, "translation job"),
    ({"project_id": "other"}, JOB, "specified project"),
    ({"job_id": "other"}, JOB, "specified project"),
    ({"parent_task_id": "other"}, JOB, "run-owned"),
    ({}, "mod release without provenance", "job ID"),
])
def test_rejects_jobs_without_exact_completed_run_identity(changes, version, error):
    responses = agent_payload([], [])
    responses[JOB_ROUTE].update(changes)
    with pytest.raises(source.AuditSourceError, match=error):
        source.snapshot_from_agent(responses.__getitem__, PROJECT, JOB, version)


@pytest.mark.parametrize("mutate,error", [
    ({"target_str": "stale"}, "older translation"),
    ({"source_file": "Stale/en.csv"}, "different captured source"),
    ({"target_lang": "fr"}, "selected run and language"),
    ({"run_id": "foreign-run"}, "selected run and language"),
    ({"file_name": "../unrelated.csv"}, "unsafe output artifacts"),
])
def test_rejects_misbound_marks(tmp_path, mutate, error):
    root, target, relative, _ = resource_package(tmp_path)
    issue = workshop_issue(target, relative, "open", "Use $COUNT$\\nthen [Run]", '使用 $COUNT$\\n"[Run]"')
    write_workshop(root, [{**issue, **mutate}])
    responses = agent_payload([root], [projection_issue(relative, "open")])
    with pytest.raises(source.AuditSourceError, match=error):
        source.snapshot_from_agent(responses.__getitem__, PROJECT, JOB, JOB)


def test_missing_sidecar_is_not_evidence_of_release(tmp_path):
    root, _, _, _ = resource_package(tmp_path, rows=[("key", "source", "candidate", False)])
    (root / source.WORKSHOP_ISSUES).unlink()
    responses = agent_payload([root], [])
    with pytest.raises(source.AuditSourceError, match="Incomplete"):
        source.snapshot_from_agent(responses.__getitem__, PROJECT, JOB, JOB)


def test_refuses_public_only_flags(tmp_path):
    root, _, relative, _ = resource_package(tmp_path, rows=[("key", "source", "candidate", False)])
    responses = agent_payload([root], [projection_issue(relative, "key", "glossary_mismatch")])
    with pytest.raises(source.AuditSourceError, match="Active status counts differ"):
        source.snapshot_from_agent(responses.__getitem__, PROJECT, JOB, JOB)


def test_rejects_shared_multilingual_status(tmp_path):
    rows = [("key", "source", "candidate", False)]
    root, _, _, _ = resource_package(tmp_path, "fr", "fr", rows=rows)
    another_root, _, _, _ = resource_package(tmp_path, "de", "de", rows=rows)
    (another_root / "de").rename(root / "de")
    responses = agent_payload([root], [])
    with pytest.raises(source.AuditSourceError, match="shared multilingual"):
        source.snapshot_from_agent(responses.__getitem__, PROJECT, JOB, JOB)


def test_detects_change_during_capture(tmp_path):
    root, target, _, _ = resource_package(tmp_path, rows=[("key", "source", "candidate", False)])
    responses = agent_payload([root], [])

    def get(route):
        if route == VALIDATION_ROUTE:
            target.write_text('key,"replacement during read"\n', encoding="utf-8")
        return responses[route]

    with pytest.raises(source.AuditSourceError, match="changed during the read"):
        source.snapshot_from_agent(get, PROJECT, JOB, JOB)


def test_rejects_a_root_reused_by_another_run(tmp_path):
    root, _, _, _ = resource_package(tmp_path, rows=[("key", "source", "candidate", False)])
    shared = root.rename(tmp_path / "shared-output")
    responses = agent_payload([shared], [])
    with pytest.raises(source.AuditSourceError, match="exact run"):
        source.snapshot_from_agent(responses.__getitem__, PROJECT, JOB, JOB)


def test_local_get_rejects_redirects_and_uses_no_provider_or_proxy(monkeypatch):
    calls = []

    class Response(BytesIO):
        status = 302

    class Connection:
        def __init__(self, host, port, timeout):
            calls.append((host, port, timeout))

        def request(self, method, path):
            calls.append((method, path))

        def getresponse(self):
            return Response(b'{}')

        def close(self):
            calls.append("closed")

    monkeypatch.setattr(source.http.client, "HTTPConnection", Connection)
    with pytest.raises(source.AuditSourceError, match="302"):
        source.agent_getter(1453)(JOB_ROUTE)
    assert calls == [("127.0.0.1", 1453, 30), ("GET", JOB_ROUTE), "closed"]
