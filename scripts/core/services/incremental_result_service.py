"""Persist the incremental engine's entry results in the public task result."""

import logging


def report_embedded_workshop_failure(export, warnings, target_lang):
    logging.getLogger(__name__).exception("Embedded workshop failed for %s", target_lang)
    code = "incremental_embedded_workshop_failed"
    warnings.append({
        "code": code,
        "target_lang": target_lang,
        "message": "Translation output was saved, but format repair did not finish.",
    })
    return {**export, "embedded_workshop": {"status": "failed", "code": code}}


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
