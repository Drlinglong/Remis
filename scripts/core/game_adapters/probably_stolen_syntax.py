"""Probably Stolen text rules, independent of Paradox script syntax.

Evidence: native CSVs and reviewed CyberElectronics strings use bracketed UI
labels, brace arguments and Unity-style rich text. Unknown brace arguments and
angle tags remain intact conservatively; this does not establish universal Mod
syntax support. No text is masked before translation.
"""
import re
from collections import Counter

from .contracts import Diagnostic

SYNTAX_VERSION = "probably-stolen-syntax-v2"
SYNTAX_INSTRUCTIONS = (
    "Translate all visible text, including words inside square brackets; keep the brackets. "
    "Preserve brace arguments such as {0}, {0:N2} and {name}, escaped braces {{ and }}, "
    "rich-text tags and their attributes, and literal backslash-n exactly. "
    "Dollar signs are ordinary text, not Paradox variable delimiters. "
    "Do not apply Paradox scope, concept, icon or formatting syntax. "
    "Keep each entry complete and separate; never omit or summarize sentences."
)
ARGUMENT = re.compile(r"\{\{|\}\}|\{[^{}\r\n]+\}")
TAG = re.compile(r"</?[A-Za-z][^<>\r\n]*>|<#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?>")
BRACKET = re.compile(r"[\[\]]")


def _difference(code, label, source, target):
    before, after = Counter(source), Counter(target)
    if before == after:
        return []
    missing = list((before - after).elements())
    extra = list((after - before).elements())
    return [Diagnostic(code, f"{label}: missing {missing!r}; extra {extra!r}", severity="error")]


def validate(source, target):
    issues = _difference("protected_token_mismatch", "Brace arguments",
                         ARGUMENT.findall(source), ARGUMENT.findall(target))
    source_tags, target_tags = TAG.findall(source), TAG.findall(target)
    if source_tags != target_tags:
        issues.append(Diagnostic("rich_text_mismatch", "Preserve rich-text tag order and attributes", severity="error"))
    if BRACKET.findall(source) != BRACKET.findall(target):
        issues.append(Diagnostic("display_bracket_mismatch", "Preserve display brackets; translate their contents", severity="error"))
    issues.extend(_difference("literal_newline_mismatch", "Literal newline escapes",
                              re.findall(r"\\n", source), re.findall(r"\\n", target)))
    if "\n" in target or "\r" in target:
        issues.append(Diagnostic("physical_multiline", "Native CSV requires literal \\n", severity="error"))
    return issues
