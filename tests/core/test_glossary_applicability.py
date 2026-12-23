"""Offline checks of model-visible instructions, without provider initialization."""
import json
import logging
from types import SimpleNamespace

import pytest

from scripts.core import base_handler as base
from scripts.core.local_handler import LocalLLMHandler
from scripts.core.parallel_types import BatchTask

SEA = "The ferry entered the port at dawn."
NET = "The firewall blocked TCP port 4040."
NAME = "The ferry belongs to Lumenwake."


@pytest.fixture
def local(monkeypatch):
    handler = object.__new__(LocalLLMHandler)
    handler.logger = logging.getLogger(__name__)
    handler.model_id = "offline"
    handler.get_provider_config = lambda: {}
    handler._build_custom_global_prompt_part = lambda context, custom_prompt=None: ""
    monkeypatch.setattr(base.prompt_manager, "get_batch_prompts", lambda game: ("", "", ""))
    monkeypatch.setattr(base.prompt_manager, "get_effective_prompt", lambda game: "")
    monkeypatch.setattr(base.prompt_manager, "get_effective_format_prompt", lambda game: "")
    entries = [
        {"entry_id": "harbor", "translations": {"en": "port", "zh-CN": "港口"},
         "raw_metadata": {"remarks": "Maritime facilities only"}},
        {"entry_id": "company", "translations": {"en": "Lumenwake", "zh-CN": "流光航运"},
         "variants": {"en": ["Lumen Wake"]}},
    ]
    monkeypatch.setattr(base.glossary_manager, "get_glossary_for_translation", lambda: {"entries": entries})
    return handler


def build(local, game, texts):
    file = SimpleNamespace(source_lang={"code": "en", "name": "English"},
                           target_lang={"code": "zh-CN", "name": "Chinese"},
                           game_profile={"id": game, "single_prompt_template": "Translate. "},
                           mod_context="A shipping company manages its own servers.")
    if game == "single":
        return local._build_single_text_prompt(texts[0], "Translate", "Fixture", file.source_lang,
                                               file.target_lang, file.mod_context, file.game_profile)
    return local._build_prompt(BatchTask(file, 0, 0, len(texts), texts))


@pytest.mark.parametrize("game", ["single", "victoria3", "probably_stolen"])
@pytest.mark.parametrize("texts", [[SEA], [NET], [SEA, NET, NAME], [NAME]])
def test_per_occurrence_policy(local, game, texts):
    if game == "single":
        texts = [" ".join(texts)]
    prompt = build(local, game, texts)
    assert all(text in prompt for text in texts)
    assert "manages its own servers" in prompt
    assert "[EXACT]" not in prompt and '"match":' not in prompt
    assert "each occurrence independently" in prompt
    assert "high priority" in prompt
    assert "translate the intended meaning" in prompt
    if any("port" in text for text in texts):
        assert "港口" in prompt and "Maritime facilities only" in prompt
    if NAME in " ".join(texts):
        assert "流光航运" in prompt and "Lumen Wake" in prompt


@pytest.mark.parametrize("game", ["victoria3", "probably_stolen"])
@pytest.mark.parametrize("kind", ["partial", "fuzzy", "phonetic"])
def test_weak_hits_remain_suggestions(local, monkeypatch, game, kind):
    terms = base.glossary_manager.extract_relevant_terms([SEA], "en", "zh-CN")
    assert (terms[0]["match_type"], terms[0]["confidence"]) == ("exact", 1.0)
    terms[0].update(match_type=kind, confidence=0.7)
    monkeypatch.setattr(base.glossary_manager, "extract_relevant_terms", lambda *args: terms)
    prompt = build(local, game, [SEA])
    assert "suggestion only" in prompt.replace("_", " ") and "港口" in prompt
    assert prompt.index("Maritime facilities only") < prompt.index("港口")
    assert "only then prefer" not in prompt.lower().replace("_", " ")
    assert "confidence" not in prompt and terms[0]["confidence"] == 0.7


@pytest.mark.parametrize("game", ["single", "victoria3", "probably_stolen"])
def test_no_candidates_add_no_policy(local, game):
    assert "each occurrence independently" not in build(local, game, ["Rain falls."])


@pytest.mark.parametrize("game", ["single", "victoria3", "probably_stolen"])
def test_variant_keeps_project_name_without_remarks(local, game):
    text = "Lumen Wake hired a new captain."
    terms = base.glossary_manager.extract_relevant_terms([text], "en", "zh-CN")
    assert terms[0]["match_type"] == "variant"
    prompt = build(local, game, [text])
    assert "流光航运" in prompt and "proper names" in prompt
    assert "without remarks" in prompt and "suggestion only" not in prompt.replace("_", " ")
    assert "[VARIANT]" not in prompt and "confidence" not in prompt


@pytest.mark.parametrize("game", ["single", "victoria3", "probably_stolen"])
def test_condition_precedes_its_own_target_in_mixed_batch(local, game):
    texts = [SEA, NET, NAME]
    prompt = build(local, game, [" ".join(texts)] if game == "single" else texts)
    assert "'port' →" not in prompt
    assert prompt.count("港口") == 1
    if game == "probably_stolen":
        entries = json.loads(prompt.split("\nGlossary: ")[1].splitlines()[0])
        by_source = {item["source"]: item for item in entries}
        scoped = by_source["port"]
        assert list(scoped) == ["source", "applies_when", "only_then_prefer", "otherwise"]
        assert scoped["applies_when"] == "Maritime facilities only"
        assert scoped["only_then_prefer"] == "港口"
        assert "Do not use this target" in scoped["otherwise"]
        assert by_source["Lumenwake"]["prefer_for_this_sense"] == "流光航运"
    else:
        assert (
            "• Source: 'port'\n"
            "  Applies when: Maritime facilities only\n"
            "  Only then prefer: '港口'\n"
            "  Otherwise: Do not use this target. Translate by sense."
        ) in prompt
        assert "Prefer for this sense: '流光航运'" in prompt
