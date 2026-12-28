from types import SimpleNamespace

import pytest

import scripts.core.archive_manager as archive_module
from scripts.core.archive_manager import ArchiveManager
from scripts.core.services.proofreading_service import ProofreadingService
from scripts.core.services.review_document import load_document, save_document


class ProjectIndex:
    def __init__(self, source, target):
        self.source = source
        self.target = target
        self.target_type = "translation"
        self.status_updates = []

    async def get_project(self, project_id):
        return {"name": "Sample", "source_language": "en", "source_path": str(self.source.parent)}

    async def get_project_files(self, project_id):
        return [
            {"file_id": "source", "file_path": str(self.source), "file_type": "source"},
            {"file_id": "target", "file_path": str(self.target), "file_type": self.target_type},
        ]

    async def update_file_status_with_kanban_sync(self, *args):
        self.status_updates.append(args)


@pytest.fixture
def review(tmp_path, monkeypatch):
    monkeypatch.setattr(archive_module, "MODS_CACHE_DB_PATH", str(tmp_path / "archive.sqlite"))
    source = tmp_path / "source" / "sample_l_english.yml"
    target = tmp_path / "translation" / "sample_l_simp_chinese.yml"
    source.parent.mkdir()
    target.parent.mkdir()
    source.write_text('l_english:\n a:0 "A"\n b:0 "B"\n', encoding="utf-8")
    target.write_bytes(b'l_simp_chinese:\r\n # target-only comment\r\n\t a:0 "Before" # note\r\n b:0 "Other edit"')
    manager = ProjectIndex(source, target)
    archive = ArchiveManager()
    mod_id = archive.get_or_create_mod_entry("Sample", "project")
    file_data = {
        "filename": source.name,
        "file_path": str(source),
        "texts_to_translate": ["A", "B"],
        "key_map": {0: {"key_part": "a:0"}, 1: {"key_part": "b:0"}},
    }
    version_id = archive.create_source_version(mod_id, [file_data])
    archive.archive_translated_results(
        version_id, {str(source): ["Before", "Older"]}, [file_data], "zh-CN",
    )
    yield SimpleNamespace(source=source, target=target, manager=manager, archive=archive,
                          service=ProofreadingService(manager, archive))
    archive.close()


def change(key="a:0", expected="Before", source="A", replacement="After"):
    return {"key": key, "occurrence": 1, "source": source, "target": expected, "replacement": replacement}


@pytest.mark.asyncio
@pytest.mark.parametrize("bom", [b"", bytes.fromhex("efbbbf")])
async def test_save_preserves_other_rows_structure_bytes_and_archive(review, bom):
    original = bom + review.target.read_bytes()
    review.target.write_bytes(original)
    document = await load_document(review.service, "project", "target")
    assert document["language"] == "zh-CN"
    assert document["unpaired_count"] == 0
    assert document["rows"][1]["protected"] is True
    assert document["rows"][0] == {
        "key": "a:0", "occurrence": 1, "source": "A", "target": "Before",
        "line_number": 3, "protected": False,
    }

    assert await save_document(review.service, "project", "target", document, [change()])
    assert review.target.read_bytes() == original.replace(b'Before', b'After')
    records = review.archive.get_entries(
        project_id="project", file_path=str(review.source), language="zh-CN",
    )
    assert {record["key"]: record["translation"] for record in records} == {
        "a:0": "After", "b:0": "Older",
    }
    assert review.manager.status_updates == []


@pytest.mark.asyncio
@pytest.mark.parametrize("which", ["source", "target"])
async def test_save_rejects_changed_source_or_target(review, which):
    document = await load_document(review.service, "project", "target")
    changed = getattr(review, which)
    changed.write_bytes(changed.read_bytes().replace(b'"A"', b'"New source"').replace(b'Before', b'New target'))
    current = review.target.read_bytes()
    with pytest.raises(ValueError, match="^stale_document$"):
        await save_document(review.service, "project", "target", document, [change()])
    assert review.target.read_bytes() == current


@pytest.mark.asyncio
async def test_save_respects_draft_and_divergent_archive_values(review):
    document = await load_document(review.service, "project", "target")
    original = review.target.read_bytes()
    with pytest.raises(ValueError, match="^unresolved_draft$"):
        await save_document(
            review.service, "project", "target", dict(document, has_draft=True), [change()],
        )
    with pytest.raises(ValueError, match="^protected_entry$"):
        await save_document(
            review.service, "project", "target", document,
            [change(key="b:0", source="B", expected="Other edit")],
        )
    assert review.target.read_bytes() == original


@pytest.mark.asyncio
async def test_review_rejects_discarded_or_repeated_keys(review):
    review.target.write_bytes(b'l_simp_chinese:\n a:0 "Before"\n')
    document = await load_document(review.service, "project", "target")
    assert document["unpaired_count"] == 1
    assert len(document["rows"]) == 1
    with pytest.raises(ValueError, match="^missing_keys$"):
        await save_document(review.service, "project", "target", document, [change()])

    with review.source.open("a", encoding="utf-8") as handle:
        handle.write(' a:0 "Another source"\n')
    with review.target.open("a", encoding="utf-8") as handle:
        handle.write(' b:0 "Older"\n a:0 "Another target"\n')
    document = await load_document(review.service, "project", "target")
    rows = [row for row in document["rows"] if row["key"] == "a:0"]
    assert [(row["occurrence"], row["target"], row["protected"]) for row in rows] == [
        (1, "Before", True), (2, "Another target", True),
    ]
    with pytest.raises(ValueError, match="^protected_entry$"):
        await save_document(review.service, "project", "target", document, [change()])


@pytest.mark.asyncio
async def test_review_rejects_source_entries_and_fallback(review):
    with pytest.raises(ValueError, match="^target_not_translation$"):
        await load_document(review.service, "project", "source")
    review.source.unlink()
    document = await load_document(review.service, "project", "target")
    assert document["write_blocked"] == "source_fallback"
    assert document["rows"] == []


@pytest.mark.asyncio
async def test_review_rolls_back_original_bytes_on_archive_failure(review, monkeypatch):
    document = await load_document(review.service, "project", "target")
    original = review.target.read_bytes()

    def fail_update(*args, **kwargs):
        assert review.target.read_bytes() != original
        raise RuntimeError("simulated write failure")

    monkeypatch.setattr(review.archive, "update_translations", fail_update)
    with pytest.raises(ValueError, match="^archive_failed$"):
        await save_document(review.service, "project", "target", document, [change()])
    assert review.target.read_bytes() == original


@pytest.mark.asyncio
async def test_review_rejects_unrepresentable_replacements(review):
    document = await load_document(review.service, "project", "target")
    original = review.target.read_bytes()
    with pytest.raises(ValueError, match="^lossy_rewrite$"):
        await save_document(review.service, "project", "target", document, [change(replacement="ending\\")])
    assert review.target.read_bytes() == original


@pytest.mark.asyncio
async def test_review_reads_existing_archive_without_initializing_it(review, monkeypatch):
    review.archive.close()
    document = await load_document(review.service, "project", "target")
    assert [row["protected"] for row in document["rows"]] == [False, True]
    assert review.archive._conn is None

    missing = review.source.parent / "no-archive.sqlite"
    monkeypatch.setattr(archive_module, "MODS_CACHE_DB_PATH", str(missing))
    document = await load_document(review.service, "project", "target")
    assert [row["protected"] for row in document["rows"]] == [False, False]
    assert review.archive._conn is None
    assert not missing.exists()


@pytest.mark.asyncio
async def test_review_does_not_guess_among_indexed_source_templates(review, monkeypatch):
    sibling = review.source.parent / "secondary" / review.source.name
    sibling.parent.mkdir()
    sibling.write_bytes(review.source.read_bytes())
    indexed = await review.manager.get_project_files("project")

    async def duplicate_source(project_id):
        return indexed + [
            {"file_id": "secondary", "file_type": "source", "file_path": str(sibling)},
        ]

    monkeypatch.setattr(review.manager, "get_project_files", duplicate_source)
    document = await load_document(review.service, "project", "target")
    assert document["write_blocked"] == "ambiguous_source"
    assert not document["rows"]


@pytest.mark.asyncio
async def test_review_distinguishes_verification_failure_after_save(review, monkeypatch):
    from scripts.core.services.proofreading_service import ProofreadingDataError

    document = await load_document(review.service, "project", "target")
    original = review.service._check_review_archive

    def fail_verify(*args, verify_saved=False):
        if verify_saved:
            raise ProofreadingDataError("archive_failed", "simulated readback failure")
        return original(*args)

    monkeypatch.setattr(review.service, "_check_review_archive", fail_verify)
    with pytest.raises(ValueError, match="^verification_failed$"):
        await save_document(review.service, "project", "target", document, [change()])
    assert b'"After"' in review.target.read_bytes()


@pytest.mark.asyncio
async def test_review_prefers_indexed_source_over_unindexed_sibling(review):
    sibling = review.target.parent / review.source.name
    sibling.write_text('l_english:\n a:0 "Wrong source"\n', encoding="utf-8")
    document = await load_document(review.service, "project", "target")
    assert document["rows"][0]["source"] == "A"


@pytest.mark.asyncio
async def test_curly_archive_and_escaped_disk_quotes_survive_review(review):
    from scripts.core.services.review_document_archive import matches_review_baseline

    assert not matches_review_baseline('“A” B', '"A" C')
    assert not matches_review_baseline('“A” B', 'A B')
    assert not matches_review_baseline('“A” B', '“A" B')
    assert not matches_review_baseline('“A” — B', '"A" - B')
    before = 'A "retro" idea. It sounds madness.'
    after = before.replace("sounds madness", "sounds like madness")
    review.target.write_bytes(review.target.read_bytes().replace(b"Before", before.replace('"', '\\"').encode()))
    review.archive.update_translations(
        "Sample", str(review.source), [{"key": "a:0", "translation": 'A “retro” idea. It sounds madness.'}],
        "zh-CN", project_id="project",
    )
    doc = await load_document(review.service, "project", "target")
    assert not doc["rows"][0]["protected"] and doc["rows"][1]["protected"]
    previous = review.target.read_bytes()
    assert await save_document(review.service, "project", "target", doc, [change(expected=before, replacement=after)])
    assert review.target.read_bytes() == previous.replace(b"sounds madness", b"sounds like madness")
    assert not (await load_document(review.service, "project", "target"))["rows"][0]["protected"]


@pytest.mark.asyncio
@pytest.mark.parametrize("second", ["b:0", "b:", "b:1"])
async def test_duplicate_base_keys_only_protect_the_colliding_rows(review, second):
    from scripts.core.services.review_document import _render
    from scripts.core.paradox_localization_parser import parse_text

    with review.source.open("a", encoding="utf-8") as stream:
        stream.write(f' {second} "Second B"\n')
    before = review.target.read_bytes() + f'\r\n {second} "Another B" # untouched'.encode()
    review.target.write_bytes(before)
    doc = await load_document(review.service, "project", "target")
    assert not doc["write_blocked"]
    assert [row["protected"] for row in doc["rows"]] == [False, True, True]
    for row in doc["rows"][1:]:
        with pytest.raises(ValueError, match="protected_entry"):
            await save_document(review.service, "project", "target", doc, [change(), dict(row, replacement="X")])
    with pytest.raises(ValueError, match="protected_entry"):
        _render(parse_text(before.decode()), {"b:0": "X"})
    assert review.target.read_bytes() == before
    assert await save_document(review.service, "project", "target", doc, [change()])
    assert review.target.read_bytes() == before.replace(b'Before', b'After')
    records = review.archive.get_entries(project_id="project", file_path=str(review.source), language="zh-CN")
    assert {item["key"]: item["translation"] for item in records} == {"a:0": "After", "b:0": "Older"}
