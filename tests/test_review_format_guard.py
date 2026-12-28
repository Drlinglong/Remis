import pytest

from scripts.core.paradox_localization_parser import escape_value, parse_text
from scripts.core.services.review_document import _render
from scripts.core.services.review_policy import block_reason


def _block_reason(source, target, edit, category="format"):
    row = {"source": source, "target": target}
    item = {"category": category, "status": "pending", "stale": False,
            "key": "key", "occurrence": 1, "replacement": edit}
    return block_reason(item, row, {"write_blocked": False}, {("key", 1): {edit}})


def test_format_can_remove_stray_bom_from_value_with_odd_existing_ascii_quotes():
    source = '#italic "Unfinished quotation $TITLE$#!\\n'
    target = '\ufeff#italic "引文 $TITLE$#!\\n'
    edit = target[1:]

    assert _block_reason(source, target, edit) is None
    assert _block_reason(source, target, edit, category="translation") == "unsafe_format"
    assert _block_reason(source, target, edit.replace("引文", "改写")) == "unsafe_format"
    assert _block_reason(source, target, edit.replace('"', "")) == "unsafe_format"
    assert _block_reason(source, target, edit.replace("$TITLE$", "")) == "unsafe_format"
    assert _block_reason(source, target, edit + "\ufeff") == "unsafe_format"

    original = 'l_simp_chinese:\n key:0 "' + escape_value(target) + '" # keep\n'
    patched = _render(parse_text(original), {"key:0": edit})
    assert patched == original.replace("\ufeff", "", 1)
    assert parse_text(patched).entries[0].value == edit


@pytest.mark.parametrize(("target", "edit"), [
    ('#ITALIC “引文 [concept]：”内层。“末句。#!”', '#ITALIC “引文 [concept]：‘内层。’末句。#!”'),
    ('“引文：”内层。“末句。”', '“引文：‘内层。’末句。”'),
    ('“引文：”甲“，”乙“。末句。”', '“引文：‘甲’，‘乙’。末句。”'),
])
def test_format_can_repair_curly_quotes_at_their_existing_positions(target, edit):
    assert _block_reason(target, target, edit) is None
    assert _block_reason(target, target, edit, category="translation") == "unsafe_format"


@pytest.mark.parametrize("edit", [
    '“甲‘乙“丙”',  # Unclosed and crossed quotes.
    '“甲‘乙’丙',  # Removed the closing quote.
    '“甲乙‘丙’”',  # Moved quote positions.
    '“甲‘改’丙”',  # Rewrote visible text as well.
    '“甲‘乙’丙"\n',  # Added a literal newline and changed a delimiter.
    '“甲‘乙’丙"',  # Changed the ASCII quote count.
    '“甲‘乙’丙”\x01',
])
def test_format_rejects_other_changes_to_quote_pattern(edit):
    target = '“甲”乙“丙”'
    assert _block_reason(target, target, edit) == "unsafe_format"
