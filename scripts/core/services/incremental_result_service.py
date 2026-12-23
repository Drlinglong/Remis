"""Project incremental output and archive diagnostics into workflow and task results."""

import logging


ARCHIVE_WRITE_FAILED = "archive_write_failed"


def report_embedded_workshop_failure(export, warnings, target_lang):
    logging.getLogger(__name__).exception("Embedded workshop failed for %s", target_lang)
    code = "incremental_embedded_workshop_failed"
    warnings.append({
        "code": code,
        "target_lang": target_lang,
        "message": "Translation output was saved, but format repair did not finish.",
    })
    return {**export, "embedded_workshop": {"status": "failed", "code": code}}


def update_archive_export(exporter, export, *, output_root, project_id, run_id, version_id):
    if not version_id:
        return export

    identity = {"project_id": project_id or "", "run_id": run_id, "source_version_id": version_id}
    result = {
        **export,
        **exporter.update_export_metadata(output_root=output_root, **identity),
        "source_version_id": version_id,
    }
    for issue in result.get("issues", []):
        issue.update(identity)
    return result


def archive_failure_result(*, target_lang, output_dirs, exports, warnings):
    logging.getLogger(__name__).exception("Incremental archive write failed for %s", target_lang)
    message = "Translation files were generated, but their archive baseline could not be saved."
    return {
        "status": "error",
        "code": ARCHIVE_WRITE_FAILED,
        "retryable": True,
        "message": message,
        "target_lang": target_lang,
        "output_dir": output_dirs[0],
        "output_dirs": list(output_dirs),
        "workshop_issue_exports": list(exports),
        "warnings": [*warnings, {"code": ARCHIVE_WRITE_FAILED, "target_lang": target_lang, "message": message}],
        "warning_count": len(warnings) + 1,
    }


def incremental_failure_fields(result):
    if result.get("code") != ARCHIVE_WRITE_FAILED:
        return {
            "attention_reason": (
                "Return to Incremental Translation, review the task diagnostics, "
                "and retry after correcting the reported input or provider problem."
            ),
            "attention_reason_code": "incremental_translation_failed_review_diagnostics",
        }

    return {
        "attention_reason": result["message"],
        "attention_reason_code": ARCHIVE_WRITE_FAILED,
        "output_dir": result["output_dir"],
        "output_dirs": result["output_dirs"],
        "warnings": result["warnings"],
        "warning_count": result["warning_count"],
        "workshop_issue_exports": result["workshop_issue_exports"],
        "result": {
            "types": ["files"],
            "output_paths": result["output_dirs"],
            "summary": result["message"],
            "metadata": {
                "summary_code": ARCHIVE_WRITE_FAILED,
                "target_lang": result["target_lang"],
                "retryable": result["retryable"],
            },
        },
    }


def build_incremental_task_result(project_id, fields, output_paths, workflow_log_paths, summary):
    counts = dict(summary or {})
    return {
        "types": ["files", "change_summary", "workflow_log"],
        "output_paths": list(dict.fromkeys(output_paths)),
        "summary": (
            f"{counts.get('new', 0)} new, {counts.get('changed', 0)} changed, "
            f"{counts.get('unchanged', 0)} unchanged entries; "
            f"{fields['warning_count']} runtime warning(s)."
        ),
        "metadata": {
            "project_id": project_id,
            "summary_code": "incremental_translation_completed",
            "processed_file_count": len(fields["file_summaries"]),
            "entry_summary": counts,
            "file_summaries": fields["file_summaries"],
            "workflow_log_paths": workflow_log_paths,
            "warning_count": fields["warning_count"],
            "warning_codes": [
                item["code"]
                for item in fields.get("warnings", [])
                if isinstance(item, dict) and item.get("code")
            ],
            "source_advancement": fields["source_advancement"],
            "context": fields["context"],
        },
    }
