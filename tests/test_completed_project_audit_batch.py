"""Synthetic applied Batch output and integrity checks for the maintainer audit."""

import hashlib
import json

import pytest

from scripts.core.batch_artifacts import fingerprint
from scripts.core.batch_rendering import render_outputs
from scripts.core.batch_sources import language_configuration
from scripts.developer_tools.completed_project_audit_batch import applied_snapshot, require_applied


@pytest.mark.parametrize("game_id, relative, body, key, adapter_id", [
    ("victoria3", "localization/english/test_l_english.yml", 'l_english:\n entry:0 "Increase $VALUE$"\n',
     "entry:0", "paradox"),
    ("surviving_mars", "test.csv", "ID,Text,Translation,VoiceActor,Context\n007,Increase $VALUE$,old,,\n",
     "007", "surviving_mars_csv"),
])
def test_frozen_applied_files(tmp_path, game_id, relative, body, key, adapter_id):
    source_root = tmp_path / "source"
    root = tmp_path / "apply_test" / "fr"
    source = {
        "project_id": "project", "source_root": str(source_root), "game_id": game_id,
        "adapter_id": adapter_id, "source_language": {"code": "en", "key": "l_english"},
        "files": [{"path": str(source_root / relative), "file_id": "file", "content": body,
                   "entries": [{"key": key, "id": "entry-id", "source": "Increase $VALUE$"}]},
                  {"file_id": "withheld"}],
    }
    collection = {"translations": {"entry-id": "Réduire $VALUE$"}, "complete_file_ids": ["file"],
                  "diagnostics": [{"code": "withheld_example"}]}
    outputs = render_outputs(source, ["file"], collection["translations"], language_configuration("fr"))
    manifest = {"id": root.parent.name, "job_id": "job", "project_id": "project", "target_locale": "fr",
                "source_artifact": fingerprint(source), "collection_artifact": fingerprint(collection),
                "file_hashes": {}}
    for relative, content in outputs.items():
        path = root / relative
        path.parent.mkdir(parents=True)
        raw = content.encode("utf-8")
        path.write_bytes(raw)
        manifest["file_hashes"][relative] = hashlib.sha256(raw).hexdigest()
    (root.parent / ".remis-batch-output.json").write_text(json.dumps(manifest), encoding="utf-8")
    job = {"id": "job", "project_id": "project", "apply_status": "applied", "apply_plan_id": manifest["id"],
           "output_paths": [str(root)], "collection_artifact": manifest["collection_artifact"]}
    require_applied(job, "project", "job", manifest["id"])
    snapshot = applied_snapshot(job, source, collection)
    assert snapshot["scope"]["unapplied_source_file_count"] == 1
    assert snapshot["scope"]["collection_diagnostic_count"] == 1
    assert len(snapshot["entries"]) == 1
    assert snapshot["entries"][0]["source"] == "Increase $VALUE$"
    assert snapshot["entries"][0]["translation"] == "Réduire $VALUE$"
    assert snapshot["entries"][0]["stratum"] == "released"
    with pytest.raises(ValueError, match="provenance"):
        applied_snapshot(job, source, {**collection, "diagnostics": []})
    with pytest.raises(ValueError, match="applied Batch job"):
        require_applied(job, "project", "job", "stale-version")
    path.write_text("changed after apply", encoding="utf-8")
    with pytest.raises(ValueError, match="translation changed"):
        applied_snapshot(job, source, collection)
