"""Native-format, integration and export-governance regression coverage."""
import json
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from scripts.core.game_adapters.probably_stolen import ProbablyStolenAdapter
from scripts.core.game_adapters.workflow_bridge import build_snapshot, write_document, MANIFEST
from scripts.core.services.game_support_service import inspect_game_support, get_game_support
from scripts.core.services.probably_stolen_export import inspect_overlay, export_overlay


@pytest.fixture
def source(tmp_path):
    root = tmp_path / "mod"
    (root / "Localization").mkdir(parents=True)
    (root / "manifest.xml").write_text('<Manifest><ID>fixture.native</ID><Assemblies><Assembly>Fixture.dll</Assembly></Assemblies></Manifest>', encoding="utf-8")
    (root / "Localization/en.csv").write_text('# comment\nhello,"Hello, {0}! <b>Open</b>\\nNext"\nquote,"Say ""yes"""\n', encoding="utf-8")
    return root


def package(source, tmp_path):
    files = build_snapshot(str(source), {"id": "probably_stolen"}, {"code": "en"})
    document = files[0]["key_map"][0]["adapter_document"]
    destination = tmp_path / "output"
    write_document(document, "probably_stolen", ['你好，{0}！ <b>打开</b>\\n下一页', '说 "好"'], destination, {"code": "zh-CN"})
    return destination


def test_native_snapshot_render_preserves_keys_quotes_and_visible_tokens(source, tmp_path):
    output = package(source, tmp_path)
    text = (output / "Localization/zh.csv").read_text(encoding="utf-8")
    assert 'quote,"说 ""好"""' in text
    assert '<b>打开</b>\\n' in text
    assert text.count('\n') == 3
    assert not (output / "manifest.xml").exists()
    assert not list(output.glob("*.dll"))
    assert inspect_overlay(output)["source_mod_id"] == "fixture.native"


@pytest.mark.parametrize("text", ['a,one\na,two\n', 'a,"line\nnext"\n', ',value\n', 'no separator\n'])
def test_reject_ambiguous_native_input(text):
    adapter = ProbablyStolenAdapter()
    doc = adapter.parse_text(text, Path("en.csv"))
    assert doc.metadata["diagnostics"]
    with pytest.raises(ValueError):
        adapter.render(doc, {}, {"code": "zh-CN"})


def test_missing_csv_is_blocker_not_no_text(source):
    (source / "Localization/en.csv").unlink()
    support = inspect_game_support("probably_stolen", str(source))
    assert support["has_blocking_diagnostics"]
    assert {item["code"] for item in support["diagnostics"]} >= {"native_locale_missing", "assembly_text_unresolved"}
    assert support["allowed_actions"] == ["inspect_diagnostics"]


@pytest.mark.asyncio
async def test_external_reference_is_rejected_before_planning_or_creating_project(source, tmp_path, monkeypatch):
    from scripts.core import project_manager
    from scripts.routers import agent
    from scripts.schemas.agent import AgentProjectPlanRequest

    managed = tmp_path / "source_mod"
    monkeypatch.setattr(project_manager, "SOURCE_DIR", str(managed))
    monkeypatch.setattr(agent, "SOURCE_DIR", str(managed))
    monkeypatch.setenv("REMIS_AGENT_IMPORT_ROOTS", str(tmp_path))
    repository = AsyncMock()
    manager = project_manager.ProjectManager(project_repository=repository)
    original = {path: path.read_bytes() for path in source.rglob("*") if path.is_file()}

    with pytest.raises(HTTPException) as rejected:
        await agent.plan_agent_project(AgentProjectPlanRequest(
            name="Fixture", folder_path=str(source), game_id="probably_stolen", import_mode="reference",
        ))
    assert rejected.value.status_code == 400
    assert rejected.value.detail["code"] == "project_copy_required"

    with pytest.raises(ValueError, match="Use copy mode"):
        await manager.create_project("Fixture", str(source), "probably_stolen", "en", import_mode="reference")
    repository.create_project.assert_not_awaited()
    assert {path: path.read_bytes() for path in source.rglob("*") if path.is_file()} == original


@pytest.mark.asyncio
async def test_agent_import_rechecks_source_errors_before_executing_plan(source, tmp_path, monkeypatch):
    from scripts.core import project_manager
    from scripts.core.agent_service import AgentRegistry
    from scripts.routers import agent, projects
    from scripts.schemas.agent import AgentProjectCreateRequest, AgentProjectInspectRequest, AgentProjectPlanRequest
    from scripts.schemas.project import CreateProjectRequest

    managed = tmp_path / "source_mod"
    repository = AsyncMock()
    manager = project_manager.ProjectManager(project_repository=repository)
    monkeypatch.setenv("REMIS_AGENT_IMPORT_ROOTS", str(tmp_path))
    monkeypatch.setattr(project_manager, "SOURCE_DIR", str(managed))
    monkeypatch.setattr(agent, "SOURCE_DIR", str(managed))
    monkeypatch.setattr(agent, "agent_registry", AgentRegistry(str(tmp_path / "agent-registry.json")))
    monkeypatch.setattr(agent, "project_manager", manager)
    monkeypatch.setattr(projects, "project_manager", manager)
    args = {"folder_path": str(source), "game_id": "probably_stolen"}
    inspect_request = AgentProjectInspectRequest(**args)
    plan_request = AgentProjectPlanRequest(name="Fixture", **args)

    inspection = await agent.inspect_agent_project(inspect_request)
    assert inspection["status"] == "ready"
    assert inspection["allowed_actions"] == ["create_project_plan"]
    plan = await agent.plan_agent_project(plan_request)
    assert plan.allowed_actions == ["approve_create_project"]

    (source / "Localization/en.csv").write_text('invalid, "unbalanced\n', encoding="utf-8")
    inspection = await agent.inspect_agent_project(inspect_request)
    assert inspection["status"] == "attention_required"
    assert inspection["allowed_actions"] == ["inspect_diagnostics"]
    assert inspection["inspection"]["game_support"]["has_blocking_diagnostics"]

    with pytest.raises(HTTPException) as planning_error:
        await agent.plan_agent_project(plan_request)
    with pytest.raises(HTTPException) as execution_error:
        await agent.create_agent_project(AgentProjectCreateRequest(plan_id=plan.plan_id, approved=True))
    with pytest.raises(HTTPException) as desktop_error:
        await projects.create_project(CreateProjectRequest(name="Fixture", source_language="en", **args))
    assert desktop_error.value.status_code == 400
    assert "Unbalanced quoted value" in desktop_error.value.detail
    for rejection in (planning_error.value, execution_error.value):
        assert rejection.status_code == 400
        assert rejection.detail["code"] == "project_source_blocked"
        assert {item["code"] for item in rejection.detail["diagnostics"]} >= {"physical_multiline_or_quote"}
    repository.create_project.assert_not_awaited()
    assert not managed.exists()
    assert not (source / ".remis_project.json").exists()


@pytest.mark.asyncio
@pytest.mark.parametrize(("import_mode", "prepared"), [("copy", False), ("copy", True), ("reference", True)])
async def test_probably_stolen_project_sidecar_uses_managed_source(source, tmp_path, monkeypatch, import_mode, prepared):
    from scripts.core import project_manager
    from scripts.core.services.probably_stolen_preparation import BINDINGS

    managed = tmp_path / "source_mod"
    monkeypatch.setattr(project_manager, "SOURCE_DIR", str(managed))
    destination = managed / source.name
    original_source = source
    if prepared:
        (source / BINDINGS).write_text('{"source_mod_id": "fixture.native"}', encoding="utf-8")
    if import_mode == "reference":
        managed.mkdir()
        source = source.rename(destination)
    repository = AsyncMock()
    repository.create_project.side_effect = lambda project: project
    manager = project_manager.ProjectManager(project_repository=repository)
    monkeypatch.setattr(manager, "refresh_project_files", AsyncMock())
    monkeypatch.setattr(manager, "log_history_event", AsyncMock())

    created = await manager.create_project("Fixture", str(source), "probably_stolen", "en", import_mode)
    assert Path(created["source_path"]) == destination
    assert json.loads((destination / ".remis_project.json").read_text(encoding="utf-8"))["config"]["source_language"] == "en"
    assert (destination / "Localization/en.csv").is_file()
    assert (destination / BINDINGS).is_file() == prepared
    assert not (original_source / ".remis_project.json").exists()


def test_native_token_validation_and_locale_mapping():
    adapter = ProbablyStolenAdapter()
    assert adapter.validate("{0} $NAME$ [ref] <b>x</b>\\n", "{0} x")
    assert adapter.validate("a", "a\nb")
    assert adapter.language_folder({"code": "pt-BR"}) == ""
    assert adapter.language_folder({"code": "ko"}) == ""
    assert set(get_game_support("probably_stolen")["supported_language_codes"]) == {"en", "zh-CN", "fr", "de", "es", "ja", "pl", "ru"}
    support = get_game_support("probably_stolen")
    assert support["output_kind"] == "independent_translation_mod"
    assert support["capabilities"]["independent_translation_mod"] is True
    assert support["shell_languages_supported"] is False


def test_export_fingerprint_and_asset_exclusion(source, tmp_path):
    output = package(source, tmp_path)
    preview = inspect_overlay(output)
    (output / "untrusted.dll").write_bytes(b"not for redistribution")
    result = export_overlay(output, tmp_path / "exports", preview["fingerprint"])
    with zipfile.ZipFile(result["output_path"]) as archive:
        prefix = result["mod_id"] + "/"
        assert set(archive.namelist()) == {prefix + name for name in ["Localization/zh.csv", "REMIS-INSTALL.txt", "remis-export.json", "manifest.xml", "Remis.ProbablyStolen.Translation.dll"]}
        assert b"fixture.native" in archive.read(prefix + "manifest.xml")
        assert b"untrusted.dll" not in archive.read(prefix + "manifest.xml")
    with (output / "Localization/zh.csv").open("a", encoding="utf-8") as handle:
        handle.write('# changed\n')
    with pytest.raises(ValueError, match="changed after preview"):
        export_overlay(output, tmp_path / "exports", preview["fingerprint"])


def test_export_rejects_manifest_path_traversal_and_review(source, tmp_path):
    output = package(source, tmp_path)
    path = output / MANIFEST
    data = json.loads(path.read_text(encoding="utf-8"))
    record = data["files"].pop("Localization/zh.csv")
    data["files"]["../outside.csv"] = record
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="Unrecognized"):
        inspect_overlay(output)
    data["files"] = {"Localization/zh.csv": record}
    record["entries"][0]["needs_review"] = True
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="review"):
        inspect_overlay(output)


@pytest.mark.parametrize("nested", [False, True])
def test_agent_export_approval_and_one_time_plan(source, tmp_path, monkeypatch, nested):
    from scripts.routers import agent
    from scripts.core.agent_service import AgentRegistry
    from scripts.web_server import app
    output = package(source, tmp_path)
    job_root = output
    if nested:
        job_root = tmp_path / "job-output"
        job_root.mkdir()
        output.rename(job_root / "zh-CN")
        output = job_root / "zh-CN"
    registry = AgentRegistry(str(tmp_path / "registry.json"))
    monkeypatch.setattr(agent, "agent_registry", registry)
    monkeypatch.setattr(agent, "DEST_DIR", str(tmp_path))
    monkeypatch.setattr(agent.project_manager, "get_project", AsyncMock(return_value={"game_id": "probably_stolen"}))
    monkeypatch.setattr(agent.task_state, "get_task", lambda _: {"status": "completed", "output_dirs": [str(job_root)]})
    registry.record_job(job_id="native-job", project_id="native-project", plan_id="fixture", kind="translation", execution_args={})
    client = TestClient(app)
    preview = client.post('/api/agent/probably-stolen/export/plan', json={"job_id": "native-job"})
    assert preview.status_code == 200, preview.text
    plan_id = preview.json()["plan_id"]
    denied = client.post('/api/agent/probably-stolen/export', json={"plan_id": plan_id})
    assert denied.status_code == 409
    assert not (tmp_path / "probably-stolen-exports").exists()
    result = client.post('/api/agent/probably-stolen/export', json={"plan_id": plan_id, "approved": True})
    assert result.status_code == 200, result.text
    assert result.json()["deployed"] is False
    assert client.post('/api/agent/probably-stolen/export', json={"plan_id": plan_id, "approved": True}).status_code == 409


def test_existing_translation_reuse_from_native_locale(source, tmp_path):
    from scripts.core.game_adapters.translation_reuse import existing_translations
    (source / 'Localization/zh.csv').write_text('hello,已有 {0} <b>文本</b>\\n\nquote,已有\n', encoding='utf-8')
    snapshot = build_snapshot(str(source), {"id": "probably_stolen"}, {"code": "en"})
    assert existing_translations(snapshot[0], {"code": "zh-CN"}) == {0: '已有 {0} <b>文本</b>\\n', 1: '已有'}


def test_registered_failed_outputs_are_not_native_translation_evidence(source, tmp_path):
    from scripts.core.game_adapters.translation_reuse import existing_translations
    output = tmp_path / "previous-job" / "de" / "Localization"
    output.mkdir(parents=True)
    (output / "de.csv").write_bytes((source / "Localization/en.csv").read_bytes())
    (source / ".remis_project.json").write_text(json.dumps({
        "config": {"translation_dirs": [str(output.parent.parent)]}
    }), encoding="utf-8")
    snapshot = build_snapshot(str(source), {"id": "probably_stolen"}, {"code": "en"})
    assert existing_translations(snapshot[0], {"code": "de"}) == {}


def test_initial_file_pipeline_and_archive_scan(source, tmp_path, monkeypatch):
    from types import SimpleNamespace
    from scripts.core import file_builder
    from scripts.core.game_adapters.workflow_bridge import discover_files
    from scripts.core.game_adapters.archive_bridge import scan_translations
    from scripts.core.services.initial_translation_snapshot_service import read_files_for_backup
    from scripts.core.services import initial_translation_file_service as output_service
    profile, language = {"id": "probably_stolen"}, {"code": "zh-CN"}
    backup = read_files_for_backup(discover_files(source, profile, {"code": "en"}), 1)
    assert not backup.issues
    item = backup.files[0]
    before = (source / "Localization/en.csv").read_bytes()
    monkeypatch.setattr(output_service, "DEST_DIR", str(tmp_path / "generated"))
    task = SimpleNamespace(file_path=item["file_path"], is_custom_loc=False, root=item["root"], loc_root=item["loc_root"])
    destination = output_service.build_dest_dir(task, language, "job", profile)
    translated = ['你好 {0}! <b>打开</b>\\n下一页', '说 "好"']
    result = file_builder.rebuild_and_write_file(item["original_lines"], item["texts_to_translate"],
        translated, item["key_map"], destination, item["filename"], {"code": "en"}, language, profile)
    assert Path(result) == Path(destination) / "Localization/zh.csv"
    assert (source / "Localization/en.csv").read_bytes() == before
    assert inspect_overlay(Path(destination))["requires_original_mod"]
    source_files = [{**item, "key_map": list(item["key_map"].values())}]
    values, count = scan_translations(source_files, [destination], "probably_stolen")
    assert count == 2 and values["zh-CN"][item["file_path"]] == translated


def test_companion_artifact_and_build_collection():
    import hashlib
    from scripts.core.services.probably_stolen_companion import runtime_payload
    from scripts.build_pipeline import backend_seed_add_data_args
    root = Path(__file__).resolve().parents[1]
    binary, receipt = runtime_payload()
    assert binary.startswith(b'MZ')
    source = root / 'tools/probably_stolen_companion/TranslationMod.cs'
    assert hashlib.sha256(source.read_bytes()).hexdigest() == receipt['source_sha256']
    assert 'data/probably_stolen_companion' in backend_seed_add_data_args(root, 'seed.db', 'projects.db')


@pytest.mark.parametrize('source,target', [('{{0}}','{0}'), ('{0:N2}','{0}'), ('x\\n','x'), ('<b>x</b>','x')])
def test_runtime_token_identity(source, target):
    assert ProbablyStolenAdapter().validate(source, target)
