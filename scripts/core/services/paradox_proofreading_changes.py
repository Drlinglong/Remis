"""Plan ordinary proofreading changes against the disk translation."""

from collections import Counter, defaultdict

from scripts.core.file_builder import patch_file_content
from scripts.core.paradox_localization_parser import parse_text, patch_text


def _submitted_translations(entries, normalize):
    submitted = defaultdict(list)
    for entry in entries:
        submitted[entry["key"].strip()].append(normalize(entry["translation"]))
    return submitted


def patch_paradox_translations(text, template_key_map, entries, normalize):
    """Return the changed document, each archive delta, and keys absent from disk."""
    source_counts = Counter(item["key_part"].strip() for item in template_key_map.values())
    target_by_key = defaultdict(list)
    for entry in parse_text(text).entries:
        target_by_key[entry.key].append(entry)

    replacements = []
    changes = []
    missing = set()
    for key, values in _submitted_translations(entries, normalize).items():
        if key not in source_counts:
            raise ValueError(f"Unknown proofreading key: {key}")
        target_entries = target_by_key.get(key, [])
        previous_values = [entry.value for entry in target_entries]
        # The current editor uses the last disk value for every row of a repeated key.
        if previous_values and (
            values == previous_values or all(value == previous_values[-1] for value in values)
        ):
            continue
        if source_counts[key] > 1 or len(target_entries) > 1 or len(set(values)) > 1:
            raise ValueError(f"Cannot identify a unique proofreading row for key: {key}")
        translation = values[-1]
        changes.append({"key": key, "translation": translation})
        if target_entries:
            replacements.append((target_entries[0], translation))
        else:
            missing.add(key)

    return patch_text(text, replacements), changes, missing


def render_proofread_template(source_lines, texts, key_map, translations, source_lang, target_lang):
    translated_texts = [
        translations.get(key_map[i]["key_part"].strip(), text)
        for i, text in enumerate(texts)
    ]
    return patch_file_content(
        source_lines, texts, translated_texts, key_map, f"l_{source_lang}", f"l_{target_lang}",
    )


def map_comment_patch_ranges(source_blocks, target_blocks, patches):
    if len(source_blocks) != len(target_blocks):
        raise ValueError("Cannot match the source and target comment blocks.")
    mapped_patches = []
    for patch in patches:
        start, end = int(patch["line_start"]) - 1, int(patch["line_end"]) - 1
        for source, target in zip(source_blocks, target_blocks):
            if (start, end) == (source["start"], source["end"]):
                mapped_patches.append(dict(patch, line_start=target["start"] + 1, line_end=target["end"] + 1))
                break
            if source["start"] <= start <= end <= source["end"] and len(source["lines"]) == len(target["lines"]):
                offset = target["start"] - source["start"]
                mapped_patches.append(dict(patch, line_start=start + offset + 1, line_end=end + offset + 1))
                break
        else:
            raise ValueError("Cannot locate the edited comment block.")
    return mapped_patches


def insert_template_rows(rendered_text, target_text, new_keys):
    """Insert new rows only when the reconstructed template matches the disk document."""
    inserted_lines = set()
    inserted_keys = set()
    for entry in parse_text(rendered_text).entries:
        if entry.key in new_keys:
            inserted_keys.add(entry.key)
            inserted_lines.update(range(entry.line_start - 1, entry.line_end))
    rendered_lines = rendered_text.splitlines(keepends=True)
    template_existing_lines = [line for i, line in enumerate(rendered_lines) if i not in inserted_lines]
    target_lines = target_text.splitlines(keepends=True)
    if inserted_keys != new_keys or [line.rstrip("\r\n") for line in template_existing_lines] != [
        line.rstrip("\r\n") for line in target_lines
    ]:
        raise ValueError("The source template no longer matches the existing translation file.")
    kept_lines = iter(target_lines)
    merged_lines = [
        line if i in inserted_lines else next(kept_lines)
        for i, line in enumerate(rendered_lines)
    ]
    if any(not line.endswith(("\r", "\n")) for line in merged_lines[:-1]):
        raise ValueError("Cannot insert a new translation next to an unterminated line.")
    return "".join(merged_lines)
