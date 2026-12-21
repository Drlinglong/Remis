"""Read the registered source and output evidence for a legacy shell baseline."""

import json
import re
from pathlib import Path

from scripts.core.paradox_localization_parser import LANGUAGE_HEADER_RE, parse_file
from scripts.core.services.game_language_policy import supports_incremental_shell
from scripts.core.services.incremental_source_paths import checked_source_path, source_root
from scripts.core.translation_collections.paths import is_reparse
from scripts.utils.i18n_utils import iso_to_paradox


def _local_file(raw_path):
    path = Path(raw_path)
    if (
        not path.is_absolute() or path.drive.startswith("\\\\")
        or any(is_reparse(part) for part in (path, *path.parents))
        or not path.is_file()
    ):
        raise ValueError("Baseline evidence must use an existing local, non-redirected file.")
    return path.resolve(strict=True)


def _read_entries(root, path, language_key):
    report = parse_file(checked_source_path(root, path))
    header = next((line.strip() for line in report.source_text.splitlines()
                   if LANGUAGE_HEADER_RE.fullmatch(line)), "")
    if not re.match(rf"^{re.escape(language_key)}:", header) or report.diagnostics:
        raise ValueError("A baseline file has the wrong language header or parsing errors.")
    entries = {item.key: item.value for item in report.eligible_entries}
    if len(entries) != len(report.eligible_entries) or not entries:
        raise ValueError("A baseline file has duplicate keys or no eligible localization entries.")
    return entries


def _source_relative(relative, target_key, source_key):
    parts = list(relative.parts)
    suffix = f"_{target_key}.yml"
    if not relative.name.endswith(suffix):
        raise ValueError("Every selected output must use the specified game language slot.")
    target_folder = target_key.removeprefix("l_")
    source_folder = source_key.removeprefix("l_")
    folders = [source_folder if item == target_folder else item for item in parts[:-1]]
    return Path(*folders, relative.name.removesuffix(suffix) + f"_{source_key}.yml")


def _verify_sidecar(root, project_id, version_id):
    path = checked_source_path(root, root / "workshop_issues.json")
    with path.open(encoding="utf-8") as stream:
        data = json.load(stream)
    if (
        not isinstance(data, dict)
        or data.get("project_id") != project_id
        or data.get("source_version_id") != version_id
        or not isinstance(data.get("run_id"), str)
        or not data["run_id"]
    ):
        raise ValueError("The selected output does not retain matching project and archive-version evidence.")
    return data["run_id"]


def read_legacy_shell_evidence(project, registered_files, version_id, shell_config, file_ids):
    """Bind a single registered output, its source, and its persisted version sidecar."""
    if not supports_incremental_shell(project.get("game_id")):
        raise ValueError("This game does not support shell-language baselines.")
    if len(set(file_ids)) != len(file_ids):
        raise ValueError("Select each baseline output file ID once.")
    targets = {row["file_id"]: row["file_path"] for row in registered_files
               if row.get("file_type") == "translation"}
    if not set(file_ids).issubset(targets):
        raise ValueError("Select only translation files registered to this project.")
    paths = [_local_file(targets[file_id]) for file_id in file_ids]
    localization_roots = {next((p for p in path.parents if p.name == "localization"), None) for path in paths}
    if len(localization_roots) != 1 or None in localization_roots:
        raise ValueError("Select the files of one registered output localization tree.")
    output_root = localization_roots.pop().parent
    source = source_root(project["source_path"])
    if output_root == source or output_root.is_relative_to(source):
        raise ValueError("Select a translation output separate from the source tree.")
    run_id = _verify_sidecar(output_root, project["project_id"], version_id)
    source_key = "l_" + iso_to_paradox(project["source_language"])
    target_key = shell_config["key"]
    registered_source = {Path(row["file_path"]).absolute() for row in registered_files
                         if row.get("file_type") == "source"}
    originals = {}
    translations = {}
    for path in paths:
        relative = _source_relative(path.relative_to(output_root), target_key, source_key)
        source_path = source / relative
        if source_path not in registered_source:
            raise ValueError("A selected output has no matching registered source file.")
        source_file = _read_entries(source, source_path, source_key)
        target_file = _read_entries(output_root, path, target_key)
        for entries, values in ((originals, source_file), (translations, target_file)):
            pairs = {(relative.as_posix(), key): value for key, value in values.items()}
            if entries.keys() & pairs.keys():
                raise ValueError("Two selected files map to the same localization entry.")
            entries.update(pairs)
    return originals, translations, {"run_id": run_id, "output_root": str(output_root)}
