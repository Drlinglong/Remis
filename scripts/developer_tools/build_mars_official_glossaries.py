"""Build the Surviving Mars glossaries extracted from official game tables.

The concept list is the bundled English / Simplified Chinese snapshot. Each
table is joined on the string ID and its wording is copied verbatim; anything
that cannot be copied safely is left out and recorded, never filled in. The one
exception: a display name whose own wording only has a forced line break may
take the wording of another ID with exactly the same English name, and says so.

    python scripts/developer_tools/build_mars_official_glossaries.py \
        --tables-dir <folder with <Language>/CurrentLanguage/Game.csv> \
        --report <decisions.json>
"""
import argparse
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.build_glossary_resources import MARS_LOCALES, RESOURCE_PATH, mars_glossary_file  # noqa: E402
from scripts.core.batch_artifacts import fingerprint  # noqa: E402
from scripts.core.glossary_distribution import distribution_snapshot  # noqa: E402
from scripts.core.glossary_terminology_entry import terminology_entry  # noqa: E402
from scripts.core.glossary_terminology_service import GlossaryTerminologyService  # noqa: E402
from scripts.schemas.glossary_terminology import ReviewedGlossaryTerm  # noqa: E402

LANGUAGES = {
    "pt-BR": ("Brazilian", "Brazilian Portuguese"), "fr": ("French", "French"),
    "de": ("German", "German"), "pl": ("Polish", "Polish"), "ru": ("Russian", "Russian"),
    "es": ("Spanish", "Spanish"), "tr": ("Turkish", "Turkish"),
}
LAYOUT = re.compile(r"<newline>|\r|\n|\u00ad")

# Judgements on official wording that matches the English (compared without case).
LEFTOVER_ENGLISH = {"feeding the future", "replicator resources"}
UNCERTAIN = {"pt-BR": {"s.h.e.p.i.d."}, "de": {"s.h.e.p.i.d."}, "tr": {"dozer rover"}}
# Proper names, abbreviations, loanwords and cognates.
KEPT = {
    "pt-BR": "banner|banners|biorobot|chanterelle|chanterelles|clone|drone|guru|hippie|hospital|kelp|"
             "marsgate|metatron|moxie|moxie 2.0|moxies|nerd|playground|playgrounds|quinoa|sexy|shiitake|"
             "social|vistas|workaholic",
    "fr": "anomalies|arcologies|barista café|barista cafés|biorobot|chanterelle|chanterelles|clone|culture|"
          "fruit|habitation|hi-tech|hippie|indulgence|infrastructure|mars nouveau|marsgate|metatron|"
          "micro fusion|nerd|passage|quinoa|ranch|safari|sanatorium|sanatoriums|sexy|shiitake|social|"
          "statue|statues|tunnel|tunnels|wildfire",
    "de": "amphitheater|apartments|banner|biotech|diner|diners|empath|enthusiast|farm|fit|gamer|guru|hi-tech|"
          "hippie|idiot|marsgate|metatron|moxie|moxie 2.0|moxies|nerd|obelisk|parks|quinoa|ranch|ranches|"
          "safari|sanatorium|sexy|shiitake|shuttle|soylent green|statue|terraforming|tourist|tunnel|"
          "vegetation|workaholic|xeno-terraforming",
    "pl": "autoregulator|biorobot|guru|marsgate|metatron|morale|nerd|obelisk|safari|sanatorium|shiitake|"
          "terraforming",
    "ru": "",
    "es": "gamer|hippie|hospital|marsgate|moxie|moxie 2.0|moxies|nerd|quinoa|safari|sexy|shiitake|social|vistas",
    "tr": "botanist|drone|guru|marsgate|metatron|moxie|moxie 2.0|safari|vegan",
}


def plain(text):
    return " ".join(LAYOUT.sub(" ", text).split())


def read_table(path):
    data = path.read_bytes()
    rows = csv.DictReader(io.StringIO(data.decode("utf-8-sig"), newline=""))
    table = {}
    for row in rows:
        if row["ID"] in table:
            raise ValueError(f"Duplicate ID {row['ID']} in {path.name}")
        table[row["ID"]] = row
    return table, hashlib.sha256(data).hexdigest()


def english_wording(row):
    return row["Translation"].strip().casefold() == row["Text"].strip().casefold()


def sense_text(sense):
    """Restate the extraction preamble without claiming a Chinese translation."""
    match = re.match(r"官方源文语境：(.*?)。以下是官方代码定义证据片段，不是英语概念重写；官方译文未改。 (.*)\Z", sense, re.S)
    if not match:
        raise ValueError(f"Unrecognised sense layout: {sense[:80]}")
    context, rest = match.groups()
    if context == "未提供附加 Context；保留现有源ID与领域绑定":
        context = "no additional context; the source ID and domain binding are kept"
    if rest.startswith("此候选未附官方 Lua T 定义"):
        rest = "No official Lua T definition is attached; no concept or mechanic was filled in."
    else:
        rest = re.sub(r"证据片段(\d+)（(.*?)）：", r"Excerpt \1 (\2): ", rest)
    result = (f"Official English source context: {context}. The excerpts below are official code "
              f"definitions, not a rewrite of the English concept. {rest}")
    if re.search(r"[\u3000-\u9fff\uff00-\uffef]", result):
        raise ValueError(f"Untranslated sense text: {sense[:80]}")
    return result


def classify(term, table, locale):
    """Return (reason to leave out or None, note about a kept row)."""
    row = table.get(term["source_id"])
    if row is None:
        return "id_missing", ""
    note = ""
    if row["Text"] != term["source"]:
        if plain(row["Text"]) != plain(term["source"]):
            return "english_differs", ""
        note = "english_layout_only"
    if not row["Translation"].strip():
        return "empty_translation", ""
    if LAYOUT.search(row["Translation"]):
        return "layout_markup", ""
    if english_wording(row):
        word = row["Text"].strip().casefold()
        if word in LEFTOVER_ENGLISH:
            return "untranslated_english", ""
        if word in UNCERTAIN.get(locale, ()):
            note = "same_as_english_uncertain"
        elif word in KEPT[locale].split("|"):
            note = "same_as_english_kept"
        else:
            note = "same_as_english_uncertain"
    return None, note


def name_use(row):
    """An object's own name field (no context) or a title, not running text."""
    context = row["Context"].strip()
    return not context or context.endswith(("title_text", "display_name", "display_name_pl"))


def borrowed_id(term, table, clean):
    """Pick the other ID whose wording may stand in for this display name, or say why none may."""
    if not any(key.startswith("context:") and "display_name" in key for key in term["context_keys"]):
        return None, "layout_markup_outside_not_a_name"
    exact = [identity for identity in clean if table[identity]["Text"] == term["source"]]
    if len({clean[identity] for identity in exact}) > 1:
        return None, "layout_markup_outside_disagree"
    usable = [identity for identity in exact if name_use(table[identity])]
    if not usable:
        return None, "layout_markup_outside_different_use"
    # Prefer the object's own name field over an encyclopedia title.
    return min(usable, key=lambda identity: (bool(table[identity]["Context"].strip()), int(identity))), ""


def markup_reason(term, table, kept_ids):
    """Say where (if anywhere) the table has this source without layout markup."""
    source = plain(term["source"])
    clean = {identity: row["Translation"] for identity, row in table.items()
             if identity != term["source_id"] and plain(row["Text"]) == source
             and row["Translation"].strip() and not LAYOUT.search(row["Translation"])
             and not english_wording(row)}
    if clean.keys() & kept_ids:
        return "layout_markup_clean_kept", clean
    return ("layout_markup_clean_outside_glossary" if clean else "layout_markup_no_clean_form"), clean


def localized_borrowed_fields(locale, origin, sense):
    language = LANGUAGES[locale][1]
    return {
        "sense": f"{sense} Wording source: the {language} wording of this ID has a forced line break, "
                 f"so the translation is copied from official ID {origin}, which has the same English name.",
        "reviewer": f"Official {language} extraction (scripted; wording from ID {origin} of the same name); "
                    "not human review or linguistic certification",
    }


def localized_term(term, row, locale, digest, note, origin=""):
    """Build one entry; origin names the other ID when the wording is not this ID's own."""
    language = LANGUAGES[locale][1]
    key = locale.lower().replace("-", "_")
    evidence = [item for item in term["evidence_refs"] if not item.get("role")]
    role = f"official {language}, copied verbatim"
    if origin:
        role += f" from ID {origin} (same English name, without the layout break)"
    evidence += [
        {"sha256": digest, "record_id": origin or term["source_id"], "role": role},
        {"sha256": digest, "record_id": term["source_id"], "role": "English ID/source alignment"},
    ]
    uncertain = note == "same_as_english_uncertain"
    fields = {
        "sense": sense_text(term["sense"]),
        "reviewer": f"Official {language} extraction (scripted, aligned by ID); "
                    "not human review or linguistic certification",
    }
    verbatim = f"official_{key}_translation_verbatim"
    if origin:
        fields = localized_borrowed_fields(locale, origin, fields["sense"])
        verbatim += "_from_other_id"
    return ReviewedGlossaryTerm.model_validate({
        **term,
        "translation": row["Translation"],
        **fields,
        "evidence_refs": evidence,
        "review_dimensions": [verbatim if name == "official_zh_cn_translation_verbatim" else name
                              for name in term["review_dimensions"]],
        "review_state": "candidate",
        "confidence": "low" if uncertain else term["confidence"],
        "reference_translations": {"en": term["source"]},
        "audit_reason": "The official wording matches the English; it may be an untranslated leftover."
                        if uncertain else "",
    })


def select_terms(concepts, table, digest, locale):
    decisions = {term["concept_id"]: classify(term, table, locale) for term in concepts}
    kept_ids = {term["source_id"] for term in concepts if not decisions[term["concept_id"]][0]}
    terms, left_out, noted = [], [], []
    for term in concepts:
        reason, note = decisions[term["concept_id"]]
        row = table.get(term["source_id"], {})
        record = {"source_id": term["source_id"], "source": term["source"],
                  "translation": row.get("Translation", "")}
        if row and row["Text"] != term["source"]:
            record["table_english"] = row["Text"]
        origin = ""
        if reason == "layout_markup":
            reason, clean = markup_reason(term, table, kept_ids)
            record["clean_forms"] = clean
            if reason == "layout_markup_clean_outside_glossary":
                origin, reason = borrowed_id(term, table, clean)
                if origin:
                    row, note = table[origin], "wording_from_other_id"
                    record.update({"translation": row["Translation"], "copied_from": origin})
        if reason:
            left_out.append({**record, "reason": reason})
            continue
        terms.append(localized_term(term, row, locale, digest, note, origin))
        if note:
            noted.append({**record, "note": note})
    return terms, left_out, noted


def snapshot(game_id, locale, terms):
    """Run the terms through the same export path as an editable glossary."""
    language = LANGUAGES[locale][1]
    entries = [terminology_entry(0, locale, term) for term in terms]
    rows = sorted((entry.model_dump() for entry in entries), key=lambda row: row["entry_id"])
    definitions, excluded, states = GlossaryTerminologyService._terms(rows, locale)
    digest = fingerprint([game_id, None, locale, rows])
    preview = {"game_id": game_id, "locale": locale, "fingerprint": digest, "entry_count": len(rows),
               "eligible_count": len(definitions), "excluded": excluded, "review_states": states}
    glossary = {
        "game_id": game_id,
        "name": f"Surviving Mars — official {language} terminology (extracted)",
        "description": f"English concepts aligned by string ID with the official {language} game table; "
                       "wording copied verbatim. Extracted by script, not human-reviewed. Provisional: "
                       "it still needs trial translation and in-game checking.",
    }
    if any(name.endswith("_from_other_id") for term in terms for name in term.review_dimensions):
        glossary["description"] += (" Some names take the wording of another ID with the same English name, "
                                    "because their own wording only has a forced line break; those entries say so.")
    return distribution_snapshot(glossary, rows, definitions, preview, digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--tables-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, default=ROOT / RESOURCE_PATH)
    parser.add_argument("--report", type=Path, help="write every left-out / flagged row to this JSON file")
    args = parser.parse_args()
    concept_file = ROOT / RESOURCE_PATH / mars_glossary_file("zh-CN")
    payload = json.loads(concept_file.read_text(encoding="utf-8"))["import_payload"]
    report = {}
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for locale in MARS_LOCALES:
        if locale not in LANGUAGES:
            continue
        table, digest = read_table(args.tables_dir / LANGUAGES[locale][0] / "CurrentLanguage" / "Game.csv")
        terms, left_out, noted = select_terms(payload["terms"], table, digest, locale)
        document = snapshot(payload["game_id"], locale, terms)
        text = json.dumps(document, ensure_ascii=False, indent=2) + "\n"
        (args.output_dir / mars_glossary_file(locale)).write_bytes(text.encode("utf-8"))
        report[locale] = {"table_sha256": digest, "kept": len(terms), "left_out": left_out, "noted": noted}
        reasons = {}
        for item in left_out:
            reasons[item["reason"]] = reasons.get(item["reason"], 0) + 1
        print(f"{locale}: kept {len(terms)}, left out {len(left_out)} {reasons}")
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
