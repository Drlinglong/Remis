# scripts/config/validators/vic3_rules.py

_NESTED_STRING_KEY = r"[^$\s|]+"
# Consume modifiers before the closing delimiter so it cannot open another match.
_NESTED_STRING_END = r"(?:\|[^$\r\n]*)?\$"

RULES = {
  "game_id": "1",
  "format_contract_id": "victoria3",
  "game_name": "Victoria 3",
  "rules": [
    {
      "name": "non_ascii_in_simple_concept_link_key",
      "check_function": "banned_chars",
      "pattern": r"\[(?!Concept\s*\()([^\]]+)\]",
      "level": "error",
      "message_key": "validation_vic3_simple_concept_link_key_non_ascii",
      "params": {
        "capture_group": 1
      }
    },
    {
      "name": "non_ascii_in_concept_function_key",
      "check_function": "banned_chars",
      "pattern": r"\[Concept\(\s*'([^']*)'\s*,",
      "level": "error",
      "message_key": "validation_vic3_concept_function_key_non_ascii",
      "params": {
        "capture_group": 1
      }
    },
    {
      "name": "non_ascii_in_scope_function_key",
      "check_function": "banned_chars",
      "pattern": r"\[SCOPE\.[a-zA-Z]+\('([^']*)'\)\]",
      "level": "error",
      "message_key": "validation_vic3_scope_function_key_non_ascii",
      "params": {
        "capture_group": 1
      }
    },
    {
      "name": "non_ascii_in_icon_tag_key",
      "check_function": "banned_chars",
      "pattern": r"@([^!]+)!",
      "level": "error",
      "message_key": "validation_vic3_icon_tag_key_non_ascii",
      "params": {
        "capture_group": 1
      }
    },
    {
      "name": "formatting_tags",
      "check_function": "formatting_tags",
      "pattern": r"#([a-zA-Z_][a-zA-Z0-9_]*)",
      "level": "warning",
      "message_key": "validation_vic3_formatting_missing_space",
      "params": {
        
        "no_space_required_tags": ["tooltippable", "tooltip"],
        "unknown_tag_error_key": "validation_vic3_unknown_formatting",
        "unsupported_formatting_details_key": "validation_vic3_unsupported_formatting",
      }
    },
    {
      "name": "non_ascii_in_formatting_tag_key",
      "check_function": "banned_chars",
      "pattern": r'#([^\s!#;]+)',
      "level": "warning",
      "message_key": "validation_vic3_formatting_tag_key_non_ascii",
      "params": {
        "capture_group": 1,
        "details_key": "validation_vic3_unsupported_formatting"
      }
    },
    {
      "name": "non_ascii_in_tooltippable_identifier",
      "check_function": "banned_chars",
      "pattern": r"#tooltippable;tooltip:<([^>]+)>",
      "level": "error",
      "message_key": "validation_vic3_tooltippable_key_non_ascii",
      "params": {
        "capture_group": 1,
        "details_key": "validation_vic3_tooltippable_found_in"
      }
    },
    {
      "name": "non_ascii_in_nested_string_key",
      "check_function": "banned_chars",
      "pattern": rf"\$({_NESTED_STRING_KEY}){_NESTED_STRING_END}",
      "level": "error",
      "message_key": "validation_vic3_nested_string_key_non_ascii",
      "params": {
        "capture_group": 1
      }
    },
    {
      "name": "mismatched_color_tags",
      "check_function": "mismatched_tags",
      "level": "warning",
      "message_key": "validation_vic3_color_tags_mismatch",
      "params": {
        "start_tag_pattern": r"#[a-zA-Z0-9_]+",
        "end_tag_string": "#!",
        "details_key": "validation_generic_color_tags_count"
      }
    },
    {
      "name": "format_marker_parity",
      "check_function": "format_marker_parity",
      "level": "warning",
      "message_key": "validation_format_marker_parity_mismatch",
      "params": {
        "start_tag_patterns": [r"#[a-zA-Z0-9_]+", r"§[a-zA-Z0-9_]+"],
        "end_tag_strings": ["#!", "§!"],
        "details_key": "validation_format_marker_parity_details"
      }
    },
    {
      "name": "variable_parity",
      "check_function": "variable_parity",
      "level": "error",
      "message_key": "validation_vic3_variable_parity_mismatch",
      "params": {
        "patterns": [rf"\${_NESTED_STRING_KEY}{_NESTED_STRING_END}", r"\[[^\]]+\]"],
        "details_key": "validation_generic_variable_parity_details"
      }
    },
    {
      "name": "structure_parity",
      "check_function": "structure_parity",
      "level": "error",
      "message_key": "validation_format_structure_mismatch"
    },
    {
      "name": "incorrect_color_symbol_vic3",
      "check_function": "formatting_tags",
      "pattern": r"(§[a-zA-Z0-9_]+)",
      "level": "warning",
      "message_key": "validation_vic3_incorrect_symbol_warning",
      "params": {
        "valid_tags": [],
        "unknown_tag_error_key": "validation_vic3_incorrect_symbol_warning",
        "unsupported_formatting_details_key": "validation_vic3_unsupported_formatting",
        "missing_space_details_key": "validation_vic3_formatting_found_at"
      }
    }
  ]
}
