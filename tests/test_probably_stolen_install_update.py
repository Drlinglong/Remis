import hashlib
import json
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from scripts.core.services.probably_stolen_install_update import deploy_package, installed_snapshot
from scripts.routers.agent_probably_stolen_install import InstallPlan, inspect


@pytest.fixture
def package(tmp_path):
    mod_id = "remis.translation." + "a" * 24
    files = {
        "manifest.xml": f"<Manifest><ID>{mod_id}</ID></Manifest>".encode(),
        "Runtime.dll": b"own runtime",
        "Localization/ja.csv": b"key,new translation",
    }
    metadata = {"source_mod_id": "original", "runtime_binary": "Runtime.dll",
                "runtime_sha256": hashlib.sha256(files["Runtime.dll"]).hexdigest(),
                "runtime_capabilities": [], "package_files": [*files, "remis-export.json"]}
    files["remis-export.json"] = json.dumps(metadata).encode()
    exports = tmp_path / "probably-stolen-exports"
    exports.mkdir()
    archive = exports / "new.zip"
    with zipfile.ZipFile(archive, "w") as z:
        for name, content in files.items():
            z.writestr(mod_id + "/" + name, content)
    mods = tmp_path / "game" / "Mods"
    mods.mkdir(parents=True)
    (mods.parent / "Probably Stolen.exe").write_bytes(b"game")
    request = InstallPlan(export_path=str(archive), mods_directory=str(mods))
    agent = SimpleNamespace(DEST_DIR=str(tmp_path))
    preview = inspect(request, agent)
    deploy_package(preview)
    target = Path(preview["destination"])
    (target / "Localization/ja.csv").write_bytes(b"key,old translation")
    return request, agent, target


def test_update_keeps_backup_and_installs_verified_new_bytes(package):
    request, agent, target = package
    with pytest.raises(ValueError, match="no implicit overwrite"):
        inspect(request, agent)
    preview = inspect(request.model_copy(update={"replace_existing": True}), agent)
    result = deploy_package(preview)
    assert result["updated"]
    assert (target / "Localization/ja.csv").read_bytes() == b"key,new translation"
    backup = Path(result["backup_directory"])
    assert (backup / "Localization/ja.csv").read_bytes() == b"key,old translation"
    assert not backup.is_relative_to(target.parent)


def test_update_rejects_changes_after_preview(package):
    request, agent, target = package
    preview = inspect(request.model_copy(update={"replace_existing": True}), agent)
    (target / "Localization/ja.csv").write_bytes(b"key,user edit")
    with pytest.raises(ValueError, match="changed since"):
        deploy_package(preview)
    assert (target / "Localization/ja.csv").read_bytes() == b"key,user edit"


def test_failed_swap_restores_original(package, monkeypatch):
    request, agent, target = package
    preview = inspect(request.model_copy(update={"replace_existing": True}), agent)
    rename = Path.rename

    def fail_new(path, destination):
        if path.name == "new":
            raise OSError("locked")
        return rename(path, destination)

    monkeypatch.setattr(Path, "rename", fail_new)
    with pytest.raises(OSError, match="locked"):
        deploy_package(preview)
    assert (target / "Localization/ja.csv").read_bytes() == b"key,old translation"


@pytest.mark.parametrize("change", ["extra", "source", "runtime"])
def test_rejects_unowned_or_tampered_directory(package, change):
    request, agent, target = package
    if change == "extra":
        (target / "user.txt").write_bytes(b"preserve")
    elif change == "runtime":
        (target / "Runtime.dll").write_bytes(b"changed")
    else:
        path = target / "remis-export.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["source_mod_id"] = "other"
        path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError):
        inspect(request.model_copy(update={"replace_existing": True}), agent)
