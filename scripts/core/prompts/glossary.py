"""Model-facing glossary policy shared by prose and compact JSON prompts."""

APPLICABILITY = (
    "Evaluate each occurrence independently using the source text, project context and any scope restrictions. "
    "Identical words can have different senses in the same batch. Spelling alone does not establish meaning. "
    "Use glossary targets consistently and give them high priority when the sense and scope fit, including for proper names. "
    "If the sense or scope does not fit, translate the intended meaning without forcing the target. "
    "Resolve ambiguity from context even for entries without remarks."
)


def suggestion_only(term):
    return term.get("match_type") in {"partial", "fuzzy", "phonetic"}


def render_glossary(terms, source_lang, target_lang):
    if not terms:
        return ""
    lines = [
        "Glossary candidates:",
        APPLICABILITY,
        "Remarks define when a glossary translation applies. Use the target only when the source context matches those Remarks.",
    ]
    for term in terms:
        source = term["translations"][source_lang]
        target = term["translations"][target_lang]
        hint = " (suggestion only)" if suggestion_only(term) else ""
        lines.append(f"• '{source}' → '{target}'{hint}")
        variants = term.get("variants", {}).get(source_lang, [])
        if variants:
            lines.append("  Variants: " + ", ".join(f"'{variant}'" for variant in variants))
        remarks = term.get("metadata", {}).get("remarks")
        if remarks:
            lines.append(f"  Remarks: {remarks}")
    lines.append("Do not add explanations to the translation output. Preserve the required response format.")
    return "\n".join(lines)
