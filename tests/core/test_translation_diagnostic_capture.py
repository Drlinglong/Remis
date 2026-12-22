import json
import logging
import time
from types import SimpleNamespace

import pytest

from scripts.core import translation_diagnostics as diagnostics
from scripts.core.file_builder import rebuild_and_write_file
from scripts.core.openai_batch_transport import OpenAIBatchTransport
from scripts.core.openai_handler import OpenAIHandler
from scripts.core.parallel_processor import ParallelProcessor
from scripts.core.parallel_types import FileTask
from scripts.core.services import legacy_batch_runner
from scripts.core.translation_cancellation import cancellable_translation_workflow
from scripts.core.translation_diagnostic_texts import file_output, initial_origin
from scripts.shared import task_state
from scripts.utils.rate_limiter import rate_limiter


def _rows(root, task_id, category):
    path = root / task_id / f"{category}.jsonl"
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _file(source):
    return FileTask(
        filename="entries_l_english.yml", file_path="localization/entries_l_english.yml",
        root="", original_lines=[], texts_to_translate=[source], key_map={0: {"key_part": "entry:0"}},
        is_custom_loc=False, target_lang={"code": "fr", "name": "French", "key": "l_french"},
        source_lang={"code": "en", "name": "English", "key": "l_english"},
        game_profile={"id": "test", "prompt_template": "Translate {source_lang_name} to {target_lang_name}."},
        mod_context="", provider_name="openai", output_folder_name="", source_dir="", dest_dir="",
        client=None, mod_name="",
    )


def _handler(create):
    handler = object.__new__(OpenAIHandler)
    handler.provider_name = "openai"
    handler.model_id = "test-model"
    handler.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    handler.logger = logging.getLogger(__name__)
    handler.get_provider_config = lambda: {"default_model": "test-model"}
    return handler


def _response(text):
    usage = {"prompt_tokens": 13, "completion_tokens": 5, "total_tokens": 18,
             "completion_tokens_details": {"reasoning_tokens": 2}, "prompt_tokens_details": {"cached_tokens": 3}}
    payload = {"model": "test-model", "usage": usage, "choices": [{"message": {"content": text}}],
               "headers": {"Authorization": "unsafe-test-value"}}
    return SimpleNamespace(model_dump=lambda **_: payload, model="test-model", usage=usage,
                           choices=[SimpleNamespace(message=SimpleNamespace(content=text))])


@pytest.mark.parametrize("stream", [True, False])
def test_regular_translation_records_scoped_retries_and_actual_file_value(tmp_path, monkeypatch, stream):
    task_id = f"translation-diagnostic-test-{stream}".lower()
    monkeypatch.setattr(diagnostics, "_root", lambda: tmp_path / "diagnostics")
    monkeypatch.setattr(legacy_batch_runner, "time", SimpleNamespace(time=time.time, sleep=lambda _: None))
    monkeypatch.setattr(rate_limiter, "wait", lambda: None)
    source = r"Source sample $TOKEN$ #P text#!\n"
    file_task = _file(source)
    requests = []

    def create(**request):
        requests.append(request)
        if len(requests) == 1:
            return _response('{"translations": []}')
        return _response('{"translations": [[1,"Translated  $TOKEN$ #P text#!\\\\n"]]}')

    handler = _handler(create)

    @cancellable_translation_workflow
    def translate(task_id):
        processor = ParallelProcessor(max_workers=1)
        if stream:
            [(_, values, _, failed)] = processor.process_files_stream(iter([file_task]), handler.translate_batch)
            assert not failed
        else:
            results, _ = processor.process_files_parallel([file_task], handler.translate_batch)
            values = results[file_task.filename]
        with file_output(file_task.file_path, initial_origin(file_task, False)):
            result = rebuild_and_write_file(
                original_lines=["l_english:\n", f' entry:0 "{source}"\n'],
                texts_to_translate=[source], translated_texts=values,
                key_map={0: {"line_num": 1, "key_part": "entry:0"}}, dest_dir=str(tmp_path),
                filename=file_task.filename, source_lang=file_task.source_lang,
                target_lang=file_task.target_lang, game_profile=file_task.game_profile,
            )
        task_state.update_task(task_id, status="completed", push=False)
        return result

    task_state.create_task(task_id, status="queued", fields={"kind": "initial_translation"})
    assert translate(task_id).endswith("entries_l_french.yml")
    assert len(requests) == 2
    assert "integer ID" in requests[0]["messages"][1]["content"]
    assert "$TOKEN$ #P text#!" in requests[0]["messages"][1]["content"]
    assert requests[0] == requests[1]

    root = tmp_path / "diagnostics"
    events = _rows(root, task_id, "events")
    assert any(row["event"] == "batch_retry_scheduled" for row in events)
    assert all("Source sample" not in json.dumps(row) and "Translated" not in json.dumps(row) for row in events)
    assert "Source sample" not in json.dumps(_rows(root, task_id, "prompts"))
    payloads = _rows(root, task_id, "payloads")
    assert [row["batch"]["attempt"] for row in payloads] == [1, 1, 2, 2]
    assert "unsafe-test-value" not in json.dumps(payloads)
    usage = _rows(root, task_id, "usage")
    assert usage[-1]["data"]["output_tokens"] == 5
    assert usage[-1]["data"]["reasoning_tokens"] == 2
    assert usage[-1]["data"]["cached_input_tokens"] == 3
    assert usage[-1]["data"]["request_id"] == payloads[-1]["data"]["request_id"]
    batch, output = _rows(root, task_id, "texts")
    assert batch["data"]["source_indices"] == [0]
    assert batch["data"]["sources"] == [source]
    assert batch["data"]["parsed_translations"][0].startswith("Translated")
    written = output["data"]["entries"][0]
    assert written["localization_key"] == "entry:0"
    assert written["source"] == source and written["origin"] == "model"
    assert written["translation"].startswith("Translated $TOKEN$")
    assert diagnostics.list_tasks()[0]["status"] == "completed"


@pytest.mark.asyncio
async def test_native_response_records_original_envelope_with_independent_usage(tmp_path, monkeypatch):
    monkeypatch.setattr(diagnostics, "_root", lambda: tmp_path)
    task_id = "native-diagnostic-test"
    diagnostics.start_task(task_id)
    transport = OpenAIBatchTransport(lambda: None)
    native_request = {"model": "gpt-6-luna", "input": "Source sample $TOKEN$"}

    async def request(method, path, *, payload):
        assert (method, path, payload) == ("POST", "/responses", native_request)
        return {"status": "completed", "output": [], "usage": {
            "input_tokens": 12, "output_tokens": 8, "input_tokens_details": {"cached_tokens": 4},
            "output_tokens_details": {"reasoning_tokens": 3},
        }}

    monkeypatch.setattr(transport, "_request", request)
    with diagnostics.task_scope(task_id), diagnostics.batch_scope(batch_index=2):
        assert "choices" in await transport.complete(native_request)
    response = _rows(tmp_path, task_id, "payloads")[1]
    usage = _rows(tmp_path, task_id, "usage")[0]
    assert "choices" not in response["data"]["body"]
    assert response["batch"] == {"batch_index": 2}
    assert usage["data"]["input_tokens"] == 12 and usage["data"]["output_tokens"] == 8
    assert usage["data"]["cached_input_tokens"] == 4 and usage["data"]["reasoning_tokens"] == 3
