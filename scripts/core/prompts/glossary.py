"""Model-facing glossary policy shared by prose and compact JSON prompts."""

APPLICABILITY = (
    "Evaluate each occurrence independently using the source text and project context. "
    "Identical words can have different senses in the same batch. Spelling alone does not establish meaning. "
    "Check the sense and all stated conditions before choosing a translation. "
    "Use glossary targets consistently and with high priority for applicable terms and proper names. "
    "Resolve ambiguity from context even for entries without remarks. "
    "If the sense or scope differs, translate the intended meaning without using that recommendation."
)


def glossary_entry(term, source_lang, target_lang):
    """Keep conditions before recommendations in both prompt formats."""
    item = {"source": term["translations"][source_lang]}
    variants = term.get("variants", {}).get(source_lang)
    if variants:
        item["variants"] = variants
    remarks = term.get("metadata", {}).get("remarks")
    if remarks:
        item["applies_when"] = remarks
    weak = term.get("match_type") in {"partial", "fuzzy", "phonetic"}
    if weak:
        key = "suggestion_only"
    else:
        key = "only_then_prefer" if remarks else "prefer_for_this_sense"
    item[key] = term["translations"][target_lang]
    if remarks:
        item["otherwise"] = (
            "Ignore this suggestion and translate by sense."
            if weak else "Do not use this target. Translate by sense."
        )
    return item


def render_glossary(terms, source_lang, target_lang):
    if not terms:
        return ""
    lines = ["Glossary candidates:", APPLICABILITY]
    for term in terms:
        item = glossary_entry(term, source_lang, target_lang)
        lines.append(f"• Source: '{item['source']}'")
        if "variants" in item:
            lines.append("  Variants: " + ", ".join(f"'{variant}'" for variant in item["variants"]))
        if "applies_when" in item:
            lines.append(f"  Applies when: {item['applies_when']}")
        if "suggestion_only" in item:
            lines.append(f"  Contextual suggestion only: '{item['suggestion_only']}'")
        elif "only_then_prefer" in item:
            lines.append(f"  Only then prefer: '{item['only_then_prefer']}'")
        else:
            lines.append(f"  Prefer for this sense: '{item['prefer_for_this_sense']}'")
        if "otherwise" in item:
            lines.append(f"  Otherwise: {item['otherwise']}")
    lines.append("Do not add explanations to the translation output. Preserve the required response format.")
    return "\n".join(lines)
