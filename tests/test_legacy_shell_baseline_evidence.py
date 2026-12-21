import json

import pytest

from scripts.core.services.legacy_shell_baseline_evidence import read_legacy_shell_evidence


@pytest.fixture
def evidence(tmp_path):
    source = tmp_path / "source"
    translation = tmp_path / "output"
    original = source / "localization" / "english" / "replace" / "test_l_english.yml"
    output = translation / "localization" / "french" / "replace" / "test_l_french.yml"
    for file in (original, output):
        file.parent.mkdir(parents=True)
    original.write_text('l_english:\n item:0 "Increase $COUNT$"\n', encoding="utf-8-sig")
    output.write_text('l_french:\n item:0 "Aumenta $COUNT$"\n', encoding="utf-8-sig")
    sidecar = translation / "workshop_issues.json"
    sidecar.write_text(json.dumps({"project_id": "test", "run_id": "legacy", "source_version_id": 56}),
                       encoding="utf-8")
    project = {"project_id": "test", "source_path": str(source), "game_id": "victoria3", "source_language": "en"}
    files = [{"file_id": "original", "file_path": str(original), "file_type": "source"},
             {"file_id": "target", "file_path": str(output), "file_type": "translation"}]
    return project, files, output, sidecar


def test_read_selected_output_and_corresponding_source(evidence):
    project, files, output, sidecar = evidence
    before = output.read_bytes()
    originals, translations, provenance = read_legacy_shell_evidence(
        project, files, 56, {"key": "l_french"}, ["target"],
    )
    key = ("localization/english/replace/test_l_english.yml", "item:0")
    assert originals == {key: "Increase $COUNT$"}
    assert translations == {key: "Aumenta $COUNT$"}
    assert provenance["run_id"] == "legacy"
    assert provenance["output_root"] == str(sidecar.parent)
    assert output.read_bytes() == before


@pytest.mark.parametrize(("version", "file_ids", "shell", "message"), [
    (42, ["target"], "l_french", "matching project and archive-version"),
    (56, ["target", "target"], "l_french", "each baseline output file ID once"),
    (56, ["original"], "l_french", "only translation files registered"),
    (56, ["target"], "l_english", "specified game language slot"),
])
def test_reject_wrong_version_files_or_slot(evidence, version, file_ids, shell, message):
    project, files, _, _ = evidence
    with pytest.raises(ValueError, match=message):
        read_legacy_shell_evidence(project, files, version, {"key": shell}, file_ids)


def test_reject_wrong_header_or_ambiguous_keys(evidence):
    project, files, output, _ = evidence
    output.write_text('l_english:\n item:0 "Aumenta"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="language header"):
        read_legacy_shell_evidence(project, files, 56, {"key": "l_french"}, ["target"])
    output.write_text('l_french:\n item:0 "Aumenta"\n item:0 "Riduci"\n', encoding="utf-8")
    with pytest.raises(ValueError, match="duplicate keys"):
        read_legacy_shell_evidence(project, files, 56, {"key": "l_french"}, ["target"])


def test_reject_unregistered_source(evidence):
    project, files, _, _ = evidence
    with pytest.raises(ValueError, match="no matching registered source"):
        read_legacy_shell_evidence(project, files[1:], 56, {"key": "l_french"}, ["target"])
