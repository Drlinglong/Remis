from scripts.developer_tools.efficiency.prompts import analyze


def test_counts_prompt_sections_and_duplicates_without_returning_text():
    numbered = (
        '1. "Arbor"\n'
        '2. Semantic hint: "generic"; Source value: "Arbor"\n'
        '3. Source value: "Arbor\\nVitae"\n'
    )
    glossary = (
        "🔍 CONTEXT-AWARE GLOSSARY INSTRUCTIONS - HIGH PRIORITY 🔍\n"
        "Glossary Reference:\n"
        "• [FUZZY] (confidence: 0.5) 'Arbor' → '树'\n"
        "  Remarks: use for trees.\n"
        "• [FUZZY] (confidence: 0.6) 'Arbor' → '树'\n"
        "• [EXACT] 'Vitae' → '生命'\n"
        "5. Do not add explanations to the translation output; preserve the required response format."
    )
    commands = (
        "LOCALIZATION COMMAND REFERENCE (reference only; never translate or output it):\n"
        "- GetDate: current date.\n"
        "END LOCALIZATION COMMAND REFERENCE"
    )
    reminder = "🚨 FINAL MANDATORY REMINDER FOR VICTORIA 3:\n- Preserve expressions.\n"
    system = "Translate the list."
    other = "--- INPUT LIST ---\n--- END OF INPUT LIST ---\n\n\n"
    message = (
        f"--- INPUT LIST ---\n{numbered}--- END OF INPUT LIST ---\n"
        f"{glossary}\n{commands}\n{reminder}"
    )

    result = analyze({"messages": [{"content": system}, {"content": message}]}, len)

    assert result == {
        "body_tokens": len(system + message),
        "source_tokens": len(numbered),
        "glossary_tokens": len(glossary),
        "command_tokens": len(commands),
        "reminder_tokens": len(reminder),
        "other_tokens": len(system + other),
        "parsed_batches": 1,
        "source_rows": 3,
        "glossary_terms": 3,
        "sense_terms": 0,
        "suggestion_terms": 0,
        "fuzzy_terms": 2,
        "weak_fuzzy_terms": 1,
        "checked_fuzzy_terms": 2,
        "unanchored_fuzzy_terms": 0,
        "duplicate_rows": 1,
        "glossary_duplicate_rows": 1,
    }


def test_leaves_invalid_input_list_in_other_text():
    text = '--- INPUT LIST ---\n1. "valid"\n3. not a JSON string\n--- END OF INPUT LIST ---'

    result = analyze({"input": [{"content": [{"type": "input_text", "text": text}]}]}, len)

    assert result["body_tokens"] == result["other_tokens"] == len(text)
    assert result["source_tokens"] == result["source_rows"] == result["parsed_batches"] == 0


def test_counts_serialized_unicode_separators_without_splitting_the_row():
    numbered = '1. "a\u2028b"\r\n'
    body = {"contents": [{"parts": [{"text": f"--- INPUT LIST ---\r\n{numbered}--- END OF INPUT LIST ---"}]}]}

    result = analyze(body, len)

    assert result["source_tokens"] == len(numbered)
    assert result["source_rows"] == result["parsed_batches"] == 1


def test_common_words_do_not_count_as_glossary_evidence():
    text = (
        "🔍 CONTEXT-AWARE GLOSSARY INSTRUCTIONS - HIGH PRIORITY 🔍\n"
        "• [FUZZY] (confidence: 0.5) 'the Ark of the Covenant' → '约柜'\n"
        "5. Do not add explanations to the translation output; preserve the required response format.\n"
        '--- INPUT LIST ---\n1. "The passing of the year"\n--- END OF INPUT LIST ---'
    )
    result = analyze({"prompt": text}, len)
    assert result["checked_fuzzy_terms"] == result["unanchored_fuzzy_terms"] == 1


def test_live_conditional_prompt_counts_visible_suggestions_without_inventing_confidence():
    from scripts.core.prompts.glossary import render_glossary

    term = {"translations": {"en": "port", "de": "Hafen"}, "metadata": {"remarks": "Maritime only"}}
    section = render_glossary([term, term, dict(term, match_type="fuzzy")], "en", "de")
    result = analyze({"prompt": "Translate\n" + section + "\n\nDone"}, len)
    assert result["glossary_tokens"] == len(section)
    assert result["glossary_terms"] == result["sense_terms"] == 3
    assert result["glossary_duplicate_rows"] == result["suggestion_terms"] == 1
    assert result["fuzzy_terms"] == result["weak_fuzzy_terms"] == 0
