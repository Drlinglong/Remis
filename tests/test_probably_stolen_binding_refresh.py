import copy
import json
import zipfile
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from tests.test_probably_stolen_managed import scan
from scripts.core.services import probably_stolen_preparation as preparation
from scripts.core.services.probably_stolen_multilingual import inspect_multilingual, export_multilingual
from scripts.core.services.probably_stolen_binding_refresh import read_project_bindings
from scripts.core.game_adapters.workflow_bridge import build_snapshot, write_document


@pytest.mark.asyncio
async def test_binding_refresh_reuses_bytes_and_rejects_changed_source_or_fingerprint(scan, tmp_path):
    selected = [scan["assemblies"][0]["entries"][0]["id"]]
    manager = type("Manager", (), {"create_project": AsyncMock(return_value={"project_id": "prepared"})})()
    binding = preparation.build_bindings(scan, selected, [])
    await preparation.prepare_project(scan, binding, "Text", "en", manager)
    prepared = Path(manager.create_project.call_args.kwargs["folder_path"])
    snapshot = build_snapshot(str(prepared), {"id": "probably_stolen"}, {"code": "en"})
    document = snapshot[0]["key_map"][0]["adapter_document"]
    output = tmp_path / "translated"
    write_document(document, "probably_stolen", ["可见名称"], output, {"code": "zh-CN"})
    original = (output / "Localization/zh.csv").read_bytes()
    updated = copy.deepcopy(binding)
    updated["assemblies"][0].update(sha256="1" * 64, mvid="new-reviewed-version")
    payload = json.dumps(updated).encode("utf-8")
    preview = inspect_multilingual([output], payload)
    assert preview["bindings_refreshed"]
    assert preview["fingerprint"] != inspect_multilingual([output])["fingerprint"]
    result = export_multilingual([output], tmp_path / "exports", preview["fingerprint"], payload)
    with zipfile.ZipFile(result["output_path"]) as archive:
        prefix = result["mod_id"] + "/"
        assert archive.read(prefix + "remis-bindings.json") == payload
        assert archive.read(prefix + "Localization/zh.csv") == original
    changed = copy.deepcopy(updated)
    changed["assemblies"][0]["entries"][0]["source"] = "Changed source"
    with pytest.raises(ValueError, match="identical source"):
        inspect_multilingual([output], json.dumps(changed).encode("utf-8"))
    updated["assemblies"][0]["mvid"] = "another-version"
    with pytest.raises(ValueError, match="changed after"):
        export_multilingual([output], tmp_path / "exports", preview["fingerprint"], json.dumps(updated).encode("utf-8"))


@pytest.mark.asyncio
async def test_binding_source_must_be_a_managed_prepared_project(tmp_path):
    manager = type("Manager", (), {"get_project": AsyncMock(return_value={"game_id": "probably_stolen", "source_path": str(tmp_path / "foreign")})})()
    with pytest.raises(ValueError, match="outside"):
        await read_project_bindings("prepared", manager, tmp_path / "managed")
