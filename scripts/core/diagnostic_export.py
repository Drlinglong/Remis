"""Build one local ZIP from an explicit selection, never from the general log directory."""
import json
import platform
from tempfile import SpooledTemporaryFile
from zipfile import ZIP_DEFLATED, ZipFile

from . import translation_diagnostics as diagnostics
from .diagnostic_privacy import scrub


def _environment():
    from scripts.app_settings import VERSION
    return {"remis": VERSION, "system": platform.system(), "release": platform.release(),
            "architecture": platform.machine(), "python": platform.python_version()}


def _copy_events(archive, path, name, selected):
    count = 0
    source = path / f"{name}.jsonl"
    if not source.is_file() or diagnostics._linked(source):
        return count
    with source.open(encoding="utf-8") as stream, archive.open(source.name, "w", force_zip64=True) as output:
        for line in stream:
            # In-flight writes and crashes can leave a partial last record.
            try:
                row = scrub(json.loads(line))
            except ValueError:
                continue
            if "usage" not in selected and isinstance(row, dict) and isinstance(row.get("data"), dict):
                row["data"].pop("model", None)
            output.write((json.dumps(row, ensure_ascii=False) + "\n").encode("utf-8"))
            count += 1
    return count


def build_archive(categories, task_id):
    selected = set(categories)
    if not selected or selected - {"environment", *diagnostics.CATEGORIES}:
        raise ValueError("Invalid selection")
    if "payloads" in selected and not {"texts", "prompts", "usage"} <= selected:
        raise ValueError("Raw messages include texts, prompts and usage")
    manifest = {"format": 1, "categories": sorted(selected), "records": {}}
    path = None
    if selected - {"environment"}:
        path = diagnostics.task_dir(task_id)
        task = next((row for row in diagnostics.list_tasks() if row["id"] == task_id), None)
        if not task:
            raise FileNotFoundError
        manifest["task"] = task
    result = SpooledTemporaryFile(max_size=4 * 1024 * 1024)
    try:
        with ZipFile(result, "w", ZIP_DEFLATED) as archive:
            if "environment" in selected:
                archive.writestr("environment.json", json.dumps(_environment()))
            for name in diagnostics.CATEGORIES:
                if name in selected:
                    manifest["records"][name] = _copy_events(archive, path, name, selected)
            archive.writestr("manifest.json", json.dumps(manifest, indent=2))
        result.seek(0)
        return result
    except BaseException:
        result.close()
        raise
