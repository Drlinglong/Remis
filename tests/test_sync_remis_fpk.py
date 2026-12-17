import json
from pathlib import Path
import subprocess

import pytest

from scripts.developer_tools.sync_remis_fpk import LOCK, PACKAGE, SHARED, VENDOR, sync


def commit(root: Path):
    subprocess.run(["git", "add", "."], cwd=root, check=True)
    subprocess.run([
        "git", "-c", "user.name=Fixture", "-c", "user.email=test@example.invalid",
        "commit", "--no-gpg-sign", "-qm", "fixture",
    ], cwd=root, check=True)


@pytest.fixture
def copies(tmp_path):
    source = tmp_path / "standalone"
    package = source / PACKAGE
    package.mkdir(parents=True)
    subprocess.run(["git", "init", "-q"], cwd=source, check=True)
    vendor = tmp_path / "vendor"
    vendor.mkdir()
    for name in SHARED:
        (package / name).write_bytes(b"example\r\n")
        (vendor / name).write_bytes(b"old\n")
    (vendor / "README.md").write_bytes(b"Remis")
    commit(source)
    sync(vendor, source, update=True)
    return vendor, source


def test_offline_check_of_bundled_reader():
    sync(VENDOR)


def test_exact_pin_and_unrelated_commits(copies):
    vendor, source = copies
    assert sync(vendor) == sync(vendor, source)
    assert (vendor / "reader.py").read_bytes() == b"example\n"
    assert (vendor / "README.md").read_bytes() == b"Remis"
    (source / "README.md").write_bytes(b"standalone")
    commit(source)
    with pytest.raises(ValueError, match="Expected upstream"):
        sync(vendor, source)
    sync(vendor, source, latest=True)


def test_drift_is_detected_before_update(copies):
    vendor, source = copies
    (source / PACKAGE / "reader.py").write_bytes(b"updated")
    with pytest.raises(ValueError, match="Commit standalone"):
        sync(vendor, source, update=True)
    commit(source)
    with pytest.raises(ValueError, match="reader.py"):
        sync(vendor, source, latest=True)
    assert (vendor / "reader.py").read_bytes() == b"example\n"
    revision = sync(vendor, source, update=True)
    assert json.loads((vendor / LOCK).read_text(encoding="utf-8"))["commit"] == revision
    assert sync(vendor) == revision
    assert (vendor / "reader.py").read_bytes() == b"updated"


def test_local_edits_are_not_overwritten(copies):
    vendor, source = copies
    (vendor / "reader.py").write_bytes(b"local")
    with pytest.raises(ValueError, match="reader.py"):
        sync(vendor)
    with pytest.raises(ValueError, match="reader.py"):
        sync(vendor, source, update=True)
    assert (vendor / "reader.py").read_bytes() == b"local"


def test_new_package_module_requires_review(copies):
    vendor, source = copies
    (source / PACKAGE / "extra.py").write_bytes(b"extra")
    commit(source)
    with pytest.raises(ValueError, match="extra.py"):
        sync(vendor, source, latest=True)
