# scripts/utils/glossary_validator.py
import logging
import re
from dataclasses import dataclass
from functools import lru_cache
from threading import Lock
from typing import List, Dict, Any

from scripts.utils import i18n
from scripts.core.parallel_types import BatchTask

# These four code points share an ASCII letter's re.IGNORECASE equivalence class.
# Translate one-to-one to keep the original word boundaries and offsets.
_ASCII_IGNORECASE = str.maketrans("ABCDEFGHIJKLMNOPQRSTUVWXYZ\u0130\u0131\u017f\u212a", "abcdefghijklmnopqrstuvwxyziisk")
_index_lock = Lock()


def _fold_ascii(text: str) -> str:
    return text.lower() if text.isascii() else text.translate(_ASCII_IGNORECASE)


def _is_word_character(char: str) -> bool:
    return char == "_" or char.isalnum()


def _uses_word_boundaries(lang_code: str) -> bool:
    return not any(lang in lang_code for lang in ("zh", "ja", "ko"))


@dataclass(frozen=True)
class _TermCounter:
    term: str
    boundaries: tuple[bool, bool] | None = None
    pattern: re.Pattern[str] | None = None

    def count(self, text: str, folded: str) -> int:
        if self.pattern is not None:
            return len(self.pattern.findall(text))
        if self.boundaries is None:
            return folded.count(self.term)

        count = offset = 0
        before_word, after_word = self.boundaries
        while (start := folded.find(self.term, offset)) != -1:
            end = start + len(self.term)
            before = _is_word_character(folded[start - 1]) if start else False
            after = _is_word_character(folded[end]) if end < len(folded) else False
            if before == before_word and after == after_word:
                count += 1
                offset = end
            else:
                offset = start + 1
        return count


class GlossaryValidator:
    """
    Validates translation consistency against a glossary.
    """

    @staticmethod
    def _get_pattern_for_lang(term: str, lang_code: str) -> str:
        """根据语言代码，为术语生成合适的正则表达式模式。"""
        if _uses_word_boundaries(lang_code):
            return r'\b' + re.escape(term) + r'\b'
        return re.escape(term)

    @classmethod
    def _compile_counter(cls, term: str, lang_code: str) -> _TermCounter:
        if not term or not term.isascii():
            pattern = cls._get_pattern_for_lang(term, lang_code)
            return _TermCounter(term, pattern=re.compile(pattern, re.IGNORECASE))
        if _uses_word_boundaries(lang_code):
            boundaries = (not _is_word_character(term[0]), not _is_word_character(term[-1]))
            return _TermCounter(term.lower(), boundaries)
        return _TermCounter(term.lower())

    @classmethod
    @lru_cache(maxsize=4)
    def _build_index(cls, pairs: tuple[tuple[str, str], ...], source_lang: str, target_lang: str) -> tuple:
        entries = []
        for source_term, target_term in pairs:
            try:
                source_counter = cls._compile_counter(source_term, source_lang)
                target_counter = cls._compile_counter(target_term, target_lang)
            except re.error as exc:
                logging.warning("Skipping glossary term due to regex error: %s", exc)
                continue
            entries.append((source_term, target_term, source_counter, target_counter))
        return tuple(entries)

    def validate_batch(self, task: BatchTask, glossary: Dict[str, str]) -> List[Dict[str, Any]]:
        """
        Validates a batch of translations against the glossary.

        Args:
            task (BatchTask): The batch task containing original and translated texts.
            glossary (Dict[str, str]): The glossary to validate against.

        Returns:
            List[Dict[str, Any]]: A list of warnings for inconsistencies.
        """
        warnings = []
        if not hasattr(task, 'translated_texts') or not task.translated_texts:
            return warnings

        original_chunk = "\n".join(task.texts)
        translated_chunk = "\n".join(task.translated_texts)

        file_path = task.file_task.filename
        batch_id = task.batch_index

        target_lang_code = task.file_task.target_lang.get("code", "").lower()
        source_lang_code = task.file_task.source_lang.get("code", "").lower()

        # Validation workers may share a glossary, including when a fresh mapping
        # is built for each batch. The ordered contents detect edits and preserve
        # the warning order. Serialize the lookup to avoid duplicate cold builds.
        pairs = tuple(glossary.items())
        with _index_lock:
            index = self._build_index(pairs, source_lang_code, target_lang_code)
        folded_original = _fold_ascii(original_chunk)
        folded_translated = _fold_ascii(translated_chunk)

        for source_term, target_term, source_counter, target_counter in index:
            source_count = source_counter.count(original_chunk, folded_original)
            if not source_count:
                continue
            translated_count = target_counter.count(translated_chunk, folded_translated)

            if source_count != translated_count:
                warnings.append({
                    "level": "warning",
                    "file_path": file_path,
                    "batch_id": batch_id,
                    "source_term": source_term,
                    "target_term": target_term,
                    "source_count": source_count,
                    "translated_count": translated_count,
                    "message": i18n.t(
                        "glossary_validator_warning",
                        file_path=file_path,
                        batch_id=batch_id + 1,
                        source_term=source_term,
                        source_count=source_count,
                        target_term=target_term,
                        translated_count=translated_count
                    )
                })

        return warnings

# Example usage (for testing purposes)
if __name__ == '__main__':
    # This is a mock setup for testing the validator logic.
    i18n.load_language('zh_CN')  # Load translations for testing
    print("--- Running Validator Self-Tests ---")

    # Mock FileTask
    class MockFileTask:
        def __init__(self, filename, source_lang, target_lang):
            self.filename = filename
            self.source_lang = source_lang
            self.target_lang = target_lang

    # Mock Glossary
    mock_glossary = {
        "convoy": "船队",
        "fleet": "舰队"
    }

    validator = GlossaryValidator()

    # --- Test Case 1: Non-CJK to CJK (e.g., English to Chinese) ---
    print("\n[Test Case 1: EN -> ZH (CJK)]")
    mock_file_task_cjk = MockFileTask(
        "en_to_zh.yml",
        source_lang={"code": "en-US"},
        target_lang={"code": "zh-CN"}
    )
    mock_batch_task_cjk = BatchTask(
        file_task=mock_file_task_cjk,
        batch_index=0,
        start_index=0,
        end_index=2,
        texts=["A single convoy.", "The whole fleet is here."]
    )

    # 1a: Incorrect CJK translation (should trigger warnings)
    print("1a: Testing incorrect CJK translation...")
    mock_batch_task_cjk.translated_texts = ["一个护卫舰。", "整个舰队都在这里。"]
    validation_warnings_cjk_fail = validator.validate_batch(mock_batch_task_cjk, mock_glossary)
    if validation_warnings_cjk_fail:
        print("  PASSED: Correctly detected inconsistency.")
        for warning in validation_warnings_cjk_fail:
            print(f"    - {warning['message']}")
    else:
        print("  FAILED: Did not detect inconsistency.")

    # 1b: Correct CJK translation (should NOT trigger warnings)
    print("\n1b: Testing correct CJK translation...")
    mock_batch_task_cjk.translated_texts = ["一个船队。", "整个舰队都在这里。"]
    validation_warnings_cjk_pass = validator.validate_batch(mock_batch_task_cjk, mock_glossary)
    if not validation_warnings_cjk_pass:
        print("  PASSED: Correctly validated translation.")
    else:
        print("  FAILED: Incorrectly flagged a valid translation.")
        for warning in validation_warnings_cjk_pass:
            print(f"    - {warning['message']}")


    # --- Test Case 2: Non-CJK to Non-CJK (e.g., English to Polish) ---
    print("\n[Test Case 2: EN -> PL (Non-CJK)]")
    mock_file_task_non_cjk = MockFileTask(
        "en_to_pl.yml",
        source_lang={"code": "en-US"},
        target_lang={"code": "pl-PL"}
    )
    mock_batch_task_non_cjk = BatchTask(
        file_task=mock_file_task_non_cjk,
        batch_index=0,
        start_index=0,
        end_index=2,
        texts=["The convoy is ready.", "Fleet is preparing."]
    )
    mock_glossary_pl = {"convoy": "konwój", "fleet": "flota"}

    # 2a: Correct Non-CJK translation
    print("2a: Testing correct Non-CJK translation...")
    mock_batch_task_non_cjk.translated_texts = ["konwój jest gotowy.", "flota przygotowuje się."]
    validation_warnings_non_cjk_pass = validator.validate_batch(mock_batch_task_non_cjk, mock_glossary_pl)
    if not validation_warnings_non_cjk_pass:
        print("  PASSED: Correctly validated translation (with word boundaries).")
    else:
        print("  FAILED: Incorrectly flagged a valid translation.")

    # 2b: Incorrect Non-CJK translation (partial match, should be ignored by \b)
    print("\n2b: Testing incorrect Non-CJK translation (partial match)...")
    mock_batch_task_non_cjk.translated_texts = ["Ten konwojent jest gotowy.", "flota przygotowuje się."] # konwojent contains konwój
    validation_warnings_non_cjk_fail = validator.validate_batch(mock_batch_task_non_cjk, mock_glossary_pl)
    if validation_warnings_non_cjk_fail:
        print("  PASSED: Correctly detected inconsistency (partial match was ignored).")
    else:
        print("  FAILED: Did not detect inconsistency.")

    print("\n--- Self-Tests Finished ---")
