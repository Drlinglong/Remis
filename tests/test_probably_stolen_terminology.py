import json
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException

from scripts.core.services.probably_stolen_terminology import constraints, violations


def term(match="exact"):
    return {"id":"currency", "translations":{"zh-CN":"信用点", "de":"Credits"},
            "match_type":match, "metadata":{"remarks":json.dumps({"literal_targets":{"de":["Credits","Credit"]}})}}


def test_explicit_terms_are_consistent_in_labels_and_long_descriptions():
    rules = constraints([term()], "zh-CN", "de")
    assert violations("150信用点", "150 Kreditpunkte", rules)
    assert violations("先准备资金，支付150信用点后拿证书", "Zahle 150 Kredite.", rules)
    assert not violations("150信用点", "Zahle 150 Credits.", rules)
    assert not violations("1信用点", "1 Credit", rules)
    assert not violations("制作人员名单", "Mitwirkende", rules)
    assert violations("150信用点", "Creditssystem", rules)


def test_fuzzy_and_unconfigured_terms_are_not_literal_constraints():
    assert constraints([term("phonetic"), term("fuzzy")], "zh-CN", "de") == []
    assert constraints([term()], "zh-CN", "fr") == []
    value = term()
    value["metadata"]["remarks"] = "only in financial context"
    assert constraints([value], "zh-CN", "de") == []


def test_portable_terminology_definitions_keep_provenance_separate():
    from pathlib import Path
    from scripts.schemas.glossary_terminology import TerminologyGlossaryImport
    root = Path(__file__).resolve().parents[1] / "data/terminology/probably-stolen"
    payloads = [TerminologyGlossaryImport.model_validate_json(path.read_text(encoding="utf-8-sig"))
                for path in sorted(root.glob("*.json"))]
    assert len(payloads) == 2 and all(not value.approved for value in payloads)
    official = next(value for value in payloads if value.scope_id is None)
    mod = next(value for value in payloads if value.scope_id == "CyberElectronics")
    assert official.terms[0].reference_translations["de"] == "Credits"
    assert len(mod.terms) == 9 and all("CyberElectronics." in term.concept_id for term in mod.terms)


@pytest.mark.asyncio
async def test_agent_binding_requires_approval_and_reuses_project_service(monkeypatch):
    from scripts.routers.agent_glossary_terminology import bind_project_glossary, ProjectGlossaryBinding
    import scripts.routers.neologism as route
    call = AsyncMock(return_value={"glossary_id":291})
    monkeypatch.setattr(route, "bind_project_neologism_glossary", call)
    with pytest.raises(HTTPException) as error:
        await bind_project_glossary("project", ProjectGlossaryBinding(glossary_id=291))
    assert error.value.status_code == 409 and not call.called
    result = await bind_project_glossary("project", ProjectGlossaryBinding(glossary_id=291, approved=True))
    assert result["glossary_id"] == 291 and call.call_args.args[0] == "project"
