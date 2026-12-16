import logging
import os
from pathlib import Path
from typing import Any, Dict, List

from scripts.core.file_builder import rebuild_and_write_file
from scripts.core.translation_diagnostic_texts import file_output, incremental_origin

logger = logging.getLogger(__name__)


class IncrementalBuildService:
    KNOWN_LANGUAGE_FOLDERS = {
        "english",
        "french",
        "german",
        "spanish",
        "russian",
        "polish",
        "braz_por",
        "japanese",
        "chinese",
        "simp_chinese",
        "trad_chinese",
        "korean",
        "turkish",
    }

    def _build_dest_root(self, file_root: str, source_path: str, lang_output_dir: Path, target_lang_info: Dict[str, Any]) -> Path:
        rel_parts = list(Path(os.path.relpath(file_root, source_path)).parts)
        target_lang_folder = target_lang_info["key"][2:]

        for index, part in enumerate(rel_parts):
            if part.lower() in self.KNOWN_LANGUAGE_FOLDERS:
                rel_parts[index] = target_lang_folder
                return lang_output_dir / Path(*rel_parts)

        if "localization" in [part.lower() for part in rel_parts]:
            loc_index = next(
                index for index, part in enumerate(rel_parts)
                if part.lower() in {"localization", "localisation"}
            )
            rel_parts.insert(loc_index + 1, target_lang_folder)

        return lang_output_dir / Path(*rel_parts)

    def build_language_output(
        self,
        processing_records: List[Dict[str, Any]],
        translated_results: Dict[str, List[str]],
        source_path: str,
        lang_output_dir: Path,
        source_lang_info: Dict[str, Any],
        target_lang_info: Dict[str, Any],
        game_profile: Dict[str, Any],
    ) -> Dict[str, Any]:
        written_files: List[str] = []
        archive_files_data: List[Dict[str, Any]] = []
        archive_results: Dict[str, List[str]] = {}
        warnings = []
        shell = target_lang_info["code"] == "custom"
        from scripts.core.game_adapters.registry import resource_adapter
        structured = resource_adapter(game_profile)

        is_surviving_mars = game_profile.get("format_adapter_id") == "surviving_mars_csv"
        for record in processing_records:
            fd = record["fd"]
            filename = fd["filename"]
            full_entries = record["full_file_entries"]
            delta_indices = record["key_delta_indices"]
            canonical_entries = fd.get("canonical_entries", ())

            ai_results = translated_results.get(fd["file_path"], [])
            if (structured or is_surviving_mars) and len(ai_results) != len(delta_indices):
                raise ValueError(f"Incomplete incremental translations for {fd['file_path']}")
            baseline = [entry["translation"] or "" for entry in full_entries] if shell else None
            if shell and (len(ai_results) != len(delta_indices) or any(not text.strip() for text in ai_results)):
                warnings.append(self._shell_warning(fd, "incomplete_translation"))
                self._record_archive_file(fd, full_entries, baseline, archive_files_data, archive_results)
                continue
            for delta_idx, trans_text in zip(delta_indices, ai_results):
                full_entries[delta_idx]["translation"] = trans_text

            all_texts = [entry["source"] for entry in full_entries]
            all_translations = [entry["translation"] or entry["source"] for entry in full_entries]

            rebuild_key_map = {}
            for index, entry in enumerate(full_entries):
                rebuild_key_map[index] = {
                    "line_num": entry["line_num"],
                    "key_part": entry["key"],
                    "entry": entry.get("entry") or (
                        canonical_entries[index]
                        if index < len(canonical_entries)
                        else None
                    ),
                }
                if structured:
                    rebuild_key_map[index].update(fd.get("adapter_key_map", {}).get(index, {}))
                elif is_surviving_mars:
                    rebuild_key_map[index]["row_index"] = rebuild_key_map[index]["entry"].row_index

            try:
                if structured and rebuild_key_map:
                    from dataclasses import replace
                    first = next(iter(rebuild_key_map.values()))
                    document = first["adapter_document"]
                    first["adapter_document"] = replace(document, metadata={**document.metadata,
                        "needs_review_keys": [e["key"] for e in full_entries if e.get("resolution") == "review"]})
                dest_root = (
                    lang_output_dir / Path(fd["file_path"]).parent
                    if is_surviving_mars
                    else self._build_dest_root(
                        file_root=fd["root"],
                        source_path=source_path,
                        lang_output_dir=lang_output_dir,
                        target_lang_info=target_lang_info,
                    )
                )
                if structured:
                    dest_root = lang_output_dir
                os.makedirs(dest_root, exist_ok=True)

                with file_output(fd["file_path"], incremental_origin(full_entries)):
                    out_path = rebuild_and_write_file(
                        original_lines=fd["original_lines"],
                        texts_to_translate=all_texts,
                        translated_texts=all_translations,
                        key_map=rebuild_key_map,
                        dest_dir=str(dest_root),
                        filename=filename,
                        source_lang=source_lang_info,
                        target_lang=target_lang_info,
                        game_profile=game_profile,
                    )
                written_files.append(out_path)
            except Exception:
                if structured or is_surviving_mars:
                    raise
                logger.exception("Failed to rebuild localization file %s", fd["file_path"])
                if shell:
                    warnings.append(self._shell_warning(fd, "output_write_failed"))
                    all_translations = baseline
                else:
                    # Keep the paid translations in the archive; the next run rebuilds this file.
                    warnings.append(self._output_write_warning(fd))

            self._record_archive_file(fd, full_entries, all_translations, archive_files_data, archive_results)

        return {
            "written_files": written_files,
            "archive_files_data": archive_files_data,
            "archive_results": archive_results,
            "warnings": warnings,
        }

    @staticmethod
    def _record_archive_file(file_data, entries, translations, files, results):
        files.append({
            "filename": file_data["filename"],
            "file_path": file_data["file_path"],
            "texts_to_translate": [entry["source"] for entry in entries],
            "key_map": [{"key_part": entry["key"]} for entry in entries],
        })
        results[file_data["file_path"]] = translations

    @staticmethod
    def _shell_warning(file_data, reason):
        filename = file_data["file_path"]
        return {"code": "shell_incremental_file_failed", "filename": filename,
                "reason": reason, "message": f"Shell file requires retry ({reason}): {filename}"}

    @staticmethod
    def _output_write_warning(file_data):
        filename = file_data["file_path"]
        return {"code": "incremental_output_write_failed", "filename": filename,
                "message": f"Output file could not be written; its translations were kept for the next run: {filename}"}

    @staticmethod
    def collect_output_warnings(build_result, warnings):
        issues = build_result.get("warnings", [])
        if issues and not build_result["written_files"]:
            raise RuntimeError("No localization files were written")
        warnings.extend(issues)
