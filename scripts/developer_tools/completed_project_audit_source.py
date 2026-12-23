"""Read a run-owned structured output and its existing validation evidence."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from hashlib import sha256
import http.client
import json
from pathlib import Path, PureWindowsPath
import re
import stat
from urllib.parse import quote

from scripts.core.game_adapters.registry import resource_adapter
from scripts.core.game_adapters.workflow_bridge import MANIFEST
from scripts.core.services.incremental_source_paths import checked_source_path, walk_source_tree
from scripts.core.translation_collections.paths import is_reparse, safe_relative
from scripts.utils.validation_issue_identity import issue_is_active


WORKSHOP_ISSUES = "workshop_issues.json"
INITIAL_KINDS = {"translation", "initial_translation"}


class AuditSourceError(ValueError):
    """The selected Remis run cannot supply a fully scoped audit input."""


def agent_getter(port: int) -> Callable[[str], dict]:
    """Keep Agent requests on the explicit loopback port, with no redirect handling."""
    if type(port) is not int or not 1 <= port <= 65535:
        raise AuditSourceError("The Remis port must be an integer between 1 and 65535.")

    def get(route: str) -> dict:
        if not route.startswith("/api/agent/") or {".", ".."}.intersection(route.split("?", 1)[0].split("/")):
            raise AuditSourceError("Only Remis Agent API routes are supported.")
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=30)
        try:
            connection.request("GET", route)
            with connection.getresponse() as response:
                if response.status != 200:
                    raise AuditSourceError(f"The Remis Agent read returned HTTP {response.status}.")
                return _object(json.load(response), "Agent response")
        except (OSError, http.client.HTTPException, json.JSONDecodeError, UnicodeError) as exc:
            raise AuditSourceError("Unable to read the selected Remis Agent data from loopback.") from exc
        finally:
            connection.close()

    return get


def _object(value, label: str) -> dict:
    if not isinstance(value, dict):
        raise AuditSourceError(f"Invalid {label} object.")
    return value


def _string(value, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise AuditSourceError(f"Missing {label}.")
    return value


def _read_object(path: Path) -> dict:
    return _object(json.loads(path.read_text(encoding="utf-8")), path.name)


def _selected_roots(job: dict, job_id: str) -> list[Path]:
    paths = job.get("output_paths")
    if not isinstance(paths, list) or not paths:
        raise AuditSourceError("The completed job has no recorded output roots.")
    # Structured initial runs allocate a separate output directory per checkpoint owner.
    # Shared or resumed roots cannot prove this job is their sole generating run.
    suffix = "-" + sha256(job_id.encode("utf-8")).hexdigest()[:12]
    roots = set()
    for value in paths:
        path = Path(_string(value, "job output path"))
        if not path.is_absolute() or path.drive.startswith("\\\\"):
            raise AuditSourceError("The job must report an absolute local output directory.")
        if (not path.name.endswith(suffix) or not path.is_dir()
                or any(is_reparse(part) for part in (path, *path.parents))):
            raise AuditSourceError("The job output directory cannot be bound to this exact run.")
        roots.add(path.resolve(strict=True))
    if len({root.name.casefold() for root in roots}) != len(roots):
        raise AuditSourceError("Recorded output roots have indistinguishable names.")
    if any(root in other.parents for root in roots for other in roots):
        raise AuditSourceError("Recorded output roots overlap.")
    return sorted(roots)


def _file_stamp(path: Path) -> tuple[int, int, int, int]:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or is_reparse(path):
        raise AuditSourceError("A run artifact is not a regular local file.")
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _manifest_entries(record: dict) -> dict[str, dict]:
    entries = record.get("entries")
    if not isinstance(entries, list):
        raise AuditSourceError("Manifest file lacks captured source entries.")
    result = {}
    for raw in entries:
        row = _object(raw, "manifest entry")
        key = _string(row.get("key"), "manifest entry key")
        if key in result or not isinstance(row.get("source"), str) or type(row.get("needs_review")) is not bool:
            raise AuditSourceError("Manifest source entries have incomplete or duplicate provenance.")
        result[key] = row
    return result


def _file_entries(root: Path, manifest: Path, relative: str, record: dict, adapter, stamps: dict) -> tuple[Path, dict]:
    source = _manifest_entries(record)
    source_file = "/".join(safe_relative(_string(record.get("source_path"), "manifest source path")))
    lang = _string(record.get("language"), "manifest target language")
    source_hash = record.get("source_hash")
    if not isinstance(source_hash, str) or not re.fullmatch(r"[a-f0-9]{64}", source_hash):
        raise AuditSourceError("Manifest resource lacks a source fingerprint.")
    target = checked_source_path(root, manifest.parent.joinpath(*safe_relative(relative)))
    stamps[target] = _file_stamp(target)
    document = adapter.parse(target)
    if any(issue.get("severity") == "error" for issue in document.metadata.get("diagnostics", [])):
        raise AuditSourceError("A recorded output resource has parser errors.")
    if len(document.entries) != len(source) or {entry.key for entry in document.entries} != source.keys():
        raise AuditSourceError("Final resource entries do not match the captured source keys.")
    records = {}
    for entry in document.entries:
        marks = []
        if source[entry.key]["needs_review"]:
            marks.append({"code": "source_changed_review_required", "status": "needs_review", "active": True,
                          "origin": "resource_manifest"})
        records[entry.key] = {
            "file": f"{root.name}/{target.relative_to(root).as_posix()}",
            "source_file": source_file,
            "key": entry.key,
            "line_number": entry.line_number,
            "source": source[entry.key]["source"],
            "translation": entry.value,
            "target_language": lang,
            "system_marks": marks,
        }
    return target, records


def _resources(root: Path, adapter, stamps: dict) -> tuple[str, dict[Path, dict[str, dict]]]:
    resources = {}
    package_ids = set()
    for directory, _, names in walk_source_tree(root):
        if MANIFEST not in names:
            continue
        path = checked_source_path(root, Path(directory) / MANIFEST)
        stamps[path] = _file_stamp(path)
        manifest = _read_object(path)
        if manifest.get("schema_version") != 1 or manifest.get("game_id") != adapter.id:
            raise AuditSourceError("The output manifest uses an unexpected schema or game adapter.")
        package_ids.add(_string(manifest.get("source_mod_id"), "manifest source Mod identity"))
        for relative, record in _object(manifest.get("files"), "manifest resource map").items():
            target, records = _file_entries(root, path, relative, _object(record, "manifest resource"), adapter, stamps)
            if target in resources:
                raise AuditSourceError("Multiple manifests claim the same resource output.")
            resources[target] = records
    if len(package_ids) != 1 or not resources:
        raise AuditSourceError("The job root lacks a single identifiable structured resource package.")
    return package_ids.pop(), resources


def _reported_path(value: str, root: Path) -> Path:
    path = Path(value.replace("\\", "/"))
    if path.is_absolute():
        return path
    if PureWindowsPath(value).is_absolute():
        raise AuditSourceError("The validation record refers to an incompatible local path.")
    return root.joinpath(*safe_relative(path.as_posix()))


def _add_workshop_issue(root: Path, resources: dict, issue: dict, project_id: str, job_id: str) -> None:
    fields = [field for field in ("file_path", "file_name") if issue.get(field)]
    paths = {_reported_path(_string(issue[field], "validation file"), root) for field in fields}
    if len(paths) != 1:
        raise AuditSourceError("A workshop mark has ambiguous output file provenance.")
    target = paths.pop()
    item = resources.get(target, {}).get(_string(issue.get("key"), "validation key"))
    if (item is None or issue.get("target_lang") != item["target_language"]
            or issue.get("project_id") != project_id or issue.get("run_id") not in (None, "", job_id)):
        raise AuditSourceError("A workshop mark cannot be paired with the selected run and language.")
    if (issue.get("source_file") and _string(issue["source_file"], "validation source file").replace("\\", "/") != item["source_file"]
            or issue.get("source_str") != item["source"]):
        raise AuditSourceError("A workshop mark refers to a different captured source entry.")
    status = _string(issue.get("status"), "validation status").lower()
    if status != "fixed" and issue.get("target_str") != item["translation"]:
        raise AuditSourceError("A workshop mark refers to an older translation value.")
    item["system_marks"].append({
        "code": _string(issue.get("error_code") or issue.get("error_type"), "validation code"),
        "status": status,
        "active": issue_is_active(issue),
        "origin": "workshop",
        **{key: issue[key] for key in ("issue_id", "classification", "severity", "details", "requires_human_review")
           if key in issue},
    })


def _read_workshop(root: Path, resources: dict, project_id: str, job_id: str, stamps: dict) -> None:
    languages = {item["target_language"] for records in resources.values() for item in records.values()}
    # Current initial translation overwrites this sidecar for each language in a shared root.
    if len(languages) > 1:
        raise AuditSourceError("The shared multilingual root lacks complete per-language workshop status.")
    path = checked_source_path(root, root / WORKSHOP_ISSUES)
    stamps[path] = _file_stamp(path)
    data = _read_object(path)
    issues = data.get("issues")
    if (data.get("project_id") != project_id or data.get("run_id") not in (None, "", job_id)
            or not isinstance(issues, list) or type(data.get("issue_count")) is not int
            or data["issue_count"] != len(issues)):
        raise AuditSourceError("The workshop sidecar lacks complete status for the selected project and run.")
    for issue in issues:
        _add_workshop_issue(root, resources, _object(issue, "workshop mark"), project_id, job_id)


def _check_public_validation(validation: dict, resources_by_root: dict, job_id: str, project_id: str) -> None:
    """Check the public projection for marks absent from the complete run-local evidence."""
    if validation.get("job_id") != job_id or validation.get("project_id") != project_id:
        raise AuditSourceError("Validation belongs to another job or project.")
    summary = _object(validation.get("summary"), "validation summary")
    issues = validation.get("items")
    if not isinstance(issues, list) or type(summary.get("total")) is not int:
        raise AuditSourceError("The job lacks a coherent validation projection.")
    names = defaultdict(set)
    all_marks = Counter()
    for root, resources in resources_by_root.items():
        for target, records in resources.items():
            names[target.relative_to(root).as_posix()].add(target)
            for key, entry in records.items():
                for mark in entry["system_marks"]:
                    if mark["active"]:
                        all_marks[target, key, mark["code"], mark["status"]] += 1
    if (summary["total"] != all_marks.total()
            or (summary.get("truncated") and len(issues) != 100)
            or (not summary.get("truncated") and len(issues) != summary["total"])):
        raise AuditSourceError("Active status counts differ between the run artifacts and the job projection.")
    for raw in issues:
        issue = _object(raw, "public validation mark")
        filename = _string(issue.get("file_name"), "public validation file").replace("\\", "/")
        path = Path(filename)
        candidates = {path} if path.is_absolute() else names[filename]
        suffix = (_string(issue.get("key"), "public validation key"),
                  _string(issue.get("code"), "public validation code"),
                  _string(issue.get("status", "detected"), "public validation status").lower())
        matches = [candidate for candidate in candidates if all_marks[(candidate, *suffix)]]
        if len(matches) != 1:
            raise AuditSourceError("A public validation mark is ambiguous or has no run-local evidence.")
        all_marks[(matches[0], *suffix)] -= 1


def snapshot_from_agent(get: Callable[[str], dict], project_id: str, job_id: str, version: str) -> dict:
    """Build an input from one completed structured initial run and its local files."""
    job_route = "/api/agent/jobs/" + quote(_string(job_id, "job ID"), safe="")
    project_route = "/api/agent/projects/" + quote(_string(project_id, "project ID"), safe="")
    job = get(job_route)
    if job.get("job_id") != job_id or job.get("project_id") != project_id:
        raise AuditSourceError("The selected job does not belong to the specified project.")
    if job.get("status") != "completed" or job.get("kind") not in INITIAL_KINDS or job.get("parent_task_id"):
        raise AuditSourceError("Direct input requires a completed, run-owned initial translation job.")
    if version != job_id:
        raise AuditSourceError("For structured initial jobs the run version is the completed job ID.")
    project = get(project_route + "/status")
    if project.get("project_id") != project_id:
        raise AuditSourceError("Project status returned a different project.")
    adapter = resource_adapter(project.get("game_id"))
    if adapter is None:
        raise AuditSourceError("Direct input requires a run-owned structured output manifest. Use a verified snapshot.")
    stamps = {}
    source_mod_ids = set()
    resources_by_root = {}
    try:
        for root in _selected_roots(job, job_id):
            source_mod_id, resources_by_root[root] = _resources(root, adapter, stamps)
            source_mod_ids.add(source_mod_id)
            _read_workshop(root, resources_by_root[root], project_id, job_id, stamps)
        if len(source_mod_ids) != 1:
            raise AuditSourceError("Job output roots refer to different source Mods.")
        _check_public_validation(get(job_route + "/validation"), resources_by_root, job_id, project_id)
        if any(_file_stamp(path) != stamp for path, stamp in stamps.items()):
            raise AuditSourceError("An output or validation artifact changed during the read.")
    except AuditSourceError:
        raise
    except (OSError, ValueError, RuntimeError) as exc:
        raise AuditSourceError("Incomplete or unsafe output artifacts for the selected run. Use a verified snapshot.") from exc
    entries = [
        entry
        for resources in resources_by_root.values()
        for records in resources.values()
        for entry in records.values()
    ]
    for entry in entries:
        entry["stratum"] = "flagged" if any(mark["active"] for mark in entry["system_marks"]) else "released"
    return {
        "project_id": project_id,
        "job_id": job_id,
        "version": version,
        "entries": entries,
        "scope": {
            "game_id": adapter.id,
            "source_mod_id": source_mod_ids.pop(),
            "output_roots": [root.name for root in resources_by_root],
            "resource_count": sum(len(resources) for resources in resources_by_root.values()),
            "target_languages": sorted({entry["target_language"] for entry in entries}),
            "version_kind": "translation_run_id",
            "source_basis": "captured structured workflow manifest",
            "status_basis": "run-local workshop status and persisted manifest review flags, checked against the job projection",
        },
    }


def read_snapshot(project_id: str, job_id: str, version: str, port: int) -> dict:
    return snapshot_from_agent(agent_getter(port), project_id, job_id, version)
