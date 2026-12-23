"""Count visible prompt sections and within-request duplicates offline."""

import json
import re
from collections.abc import Callable, Iterator


_SOURCE = re.compile(
    r"(?ms)^--- INPUT LIST ---\r?\n(?P<text>.*?)^--- END OF INPUT LIST ---[ \t]*\r?$"
)
_GLOSSARY = re.compile(
    r"(?ms)^🔍 CONTEXT-AWARE GLOSSARY INSTRUCTIONS - HIGH PRIORITY 🔍\r?\n"
    r".*?^5\. Do not add explanations to the translation output; "
    r"preserve the required response format\.[ \t]*\r?$"
)
_SENSE_GLOSSARY = re.compile(
    r"(?ms)^Glossary candidates:\r?\nEvaluate each occurrence independently .*?"
    r"^Do not add explanations to the translation output\. Preserve the required response format\.[ \t]*\r?$"
)
_SENSE_ROW = re.compile(r"(?ms)^• Source: .*?(?=^• Source: |^Do not add explanations to the translation output\.)")
_COMMAND = re.compile(
    r"(?ms)^LOCALIZATION COMMAND REFERENCE \(reference only; never translate or output it\):\r?\n"
    r".*?^END LOCALIZATION COMMAND REFERENCE[ \t]*\r?$"
)
_REMINDER = re.compile(
    r"(?m)^🚨 FINAL MANDATORY REMINDER FOR VICTORIA 3:\r?\n"
    r"(?:^- [^\r\n]*\r?\n?)+"
)
_GLOSSARY_ROW = re.compile(
    r"(?m)^• \[(?P<kind>[A-Z_]+)\]"
    r"(?: \(confidence: (?P<confidence>[0-9.]+)\))? (?P<mapping>.+)$"
)
_SOURCE_ROW = re.compile(r"^(?P<number>[0-9]+)\. (?P<value>.*)$")


def _text_blocks(value: object) -> Iterator[str]:
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict) and isinstance(value.get("text"), str):
        yield value["text"]
    elif isinstance(value, list):
        for item in value:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                yield item["text"]


def _messages(body: dict) -> Iterator[str]:
    for key in ("system", "instructions", "prompt", "system_instruction", "systemInstruction"):
        value = body.get(key)
        if isinstance(value, dict):
            value = value.get("parts")
        yield from _text_blocks(value)
    if isinstance(body.get("input"), str):
        yield body["input"]
    for key in ("messages", "input", "contents"):
        items = body.get(key)
        if isinstance(items, list):
            for item in items:
                if isinstance(item, dict):
                    yield from _text_blocks(item.get("content", item.get("parts", item)))


def _source_values(numbered: str) -> list[str] | None:
    values = []
    for index, line in enumerate(numbered.removesuffix("\n").split("\n"), 1):
        match = _SOURCE_ROW.fullmatch(line)
        if not match or match["number"] != str(index):
            return None
        raw = match["value"]
        if raw.startswith("Semantic hint: "):
            _, marker, raw = raw.partition("; Source value: ")
            if not marker:
                return None
        elif raw.startswith("Source value: "):
            raw = raw.removeprefix("Source value: ")
        try:
            value = json.loads(raw)
        except ValueError:
            return None
        if not isinstance(value, str):
            return None
        values.append(value)
    return values or None


_STOP = set("the a an and in of on for to at from by with or".split())


def _count_glossary(section, totals, source_words):
    mappings = set()
    if section.startswith("Glossary candidates:"):
        for row in _SENSE_ROW.finditer(section):
            mapping = row[0].strip()
            totals["glossary_terms"] += 1
            totals["sense_terms"] += 1
            totals["suggestion_terms"] += "  Contextual suggestion only: " in mapping
            totals["glossary_duplicate_rows"] += mapping in mappings
            mappings.add(mapping)
        return
    for row in _GLOSSARY_ROW.finditer(section):
        mapping = row["mapping"]
        totals["glossary_terms"] += 1
        totals["glossary_duplicate_rows"] += mapping in mappings
        mappings.add(mapping)
        if row["kind"] == "FUZZY":
            totals["fuzzy_terms"] += 1
            totals["weak_fuzzy_terms"] += row["confidence"] in {"0.3", "0.4", "0.5"}
            source, arrow, _ = mapping.partition("' → '")
            if arrow and source_words and source.startswith("'") and source.isascii():
                words = set(re.findall(r"\w+", source.lower())) - _STOP
                if words:
                    totals["checked_fuzzy_terms"] += 1
                    totals["unanchored_fuzzy_terms"] += words.isdisjoint(source_words)


def analyze(body: dict, count: Callable[[str], int]) -> dict[str, int]:
    """Return aggregate counts only, using the caller's tokenizer or estimate.

    Message counts exclude transport framing and provider response schemas.
    Each section is encoded independently. Remaining text is encoded in
    contiguous spans, so counts need not sum exactly across token boundaries.
    Weak fuzzy rows are those with a displayed confidence of 0.3 through 0.5.
    Duplicate source values are decoded exact matches in one numbered input;
    duplicate glossary rows match the rendered mapping within one glossary.
    """
    totals = dict.fromkeys(
        (
            "body_tokens",
            "source_tokens",
            "glossary_tokens",
            "command_tokens",
            "reminder_tokens",
            "other_tokens",
            "parsed_batches",
            "source_rows",
            "glossary_terms",
            "sense_terms",
            "suggestion_terms",
            "fuzzy_terms",
            "weak_fuzzy_terms",
            "checked_fuzzy_terms",
            "unanchored_fuzzy_terms",
            "duplicate_rows",
            "glossary_duplicate_rows",
        ),
        0,
    )
    parsed = False
    source_words = set()
    glossaries = []
    for message in _messages(body):
        totals["body_tokens"] += count(message) if message else 0
        spans = []
        for match in _SOURCE.finditer(message):
            values = _source_values(match["text"])
            if values is None:
                continue
            parsed = True
            source_words.update(re.findall(r"\w+", " ".join(values).lower()))
            totals["source_rows"] += len(values)
            totals["duplicate_rows"] += len(values) - len(set(values))
            spans.append((*match.span("text"), "source_tokens"))
        for pattern, key in (
            (_GLOSSARY, "glossary_tokens"),
            (_SENSE_GLOSSARY, "glossary_tokens"),
            (_COMMAND, "command_tokens"),
            (_REMINDER, "reminder_tokens"),
        ):
            spans.extend((*match.span(), key) for match in pattern.finditer(message))
        cursor = 0
        for start, end, key in sorted(spans):
            if start < cursor:
                continue
            if cursor < start:
                totals["other_tokens"] += count(message[cursor:start])
            section = message[start:end]
            totals[key] += count(section)
            if key == "glossary_tokens":
                glossaries.append(section)
            cursor = end
        if cursor < len(message):
            totals["other_tokens"] += count(message[cursor:])
    for section in glossaries:
        _count_glossary(section, totals, source_words)
    totals["parsed_batches"] = int(parsed)
    return totals
