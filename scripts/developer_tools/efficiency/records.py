"""Join diagnostic streams without serializing prompts, file names or translations."""
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from datetime import datetime
from statistics import median

from .prompts import analyze

TOKEN_FIELDS = ("input_tokens", "output_tokens", "cached_input_tokens", "reasoning_tokens")
STAGES = ("first", "retry", "unbatched", "unknown")


def linked(path):
    return path.is_symlink() or getattr(path, "is_junction", lambda: False)()


def read_rows(path, problems, manifest):
    if linked(path) or not path.is_file():
        problems["missing_" + path.stem] += 1
        return
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for line in stream:
            digest.update(line)
            try:
                row = json.loads(line.decode("utf-8-sig"))
                if not isinstance(row, dict) or not isinstance(row.get("data"), dict):
                    raise ValueError
            except ValueError:
                problems["invalid_" + path.stem] += 1
                continue
            yield row
    manifest[path.name] = digest.hexdigest()


def safe_label(value):
    return value if isinstance(value, str) and re.fullmatch(r"[\w./:+-]{1,96}", value) else "unknown"


def stage(batch):
    if batch is None:
        return "unbatched"
    attempt = batch.get("attempt") if isinstance(batch, dict) else None
    if type(attempt) is not int or attempt < 1:
        return "unknown"
    depth = batch.get("split_depth", 0)
    if type(depth) is not int or depth < 0:
        return "unknown"
    return "first" if attempt == 1 and depth == 0 else "retry"


def valid(n):
    return type(n) is int and n >= 0


def unbatched_kind(body):
    messages = body.get("messages") if isinstance(body, dict) else None
    if isinstance(messages, list) and messages and isinstance(messages[-1], dict):
        text = messages[-1].get("content")
        if isinstance(text, str):
            if text.startswith(("### SYSTEM ROLE\nYou are an elite Game Localization Recovery Agent",
                                "You are a Localization Recovery Analyst.")):
                return "recovery"
            if text.startswith("You are a direct, one-to-one translation engine."):
                return "single"
    return "unclassified"


def collect_requests(folder, count, issues, manifest):
    calls = defaultdict(dict)
    for stream in ("events", "usage", "payloads"):
        for row in read_rows(folder / (stream + ".jsonl"), issues, manifest):
            event, data = row.get("event"), row["data"]
            if event not in ("provider_request", "provider_response", "provider_usage", "provider_error"):
                continue
            rid = data.get("request_id")
            if not isinstance(rid, str) or not rid:
                issues["missing_id"] += 1
                continue
            call = calls[rid]
            key = stream + "_" + event[9:]
            if key in call:
                issues["duplicate_" + key] += 1
                continue
            call[key] = True
            batch = row.get("batch")
            phase = stage(batch)
            if call.setdefault("stage", phase) != phase:
                issues["stage_conflict"] += 1
            call.setdefault("model", safe_label(data.get("model")))
            call.setdefault("provider", safe_label(data.get("provider")))
            if isinstance(batch, dict):
                call["language"] = safe_label(batch.get("target_language"))
            if key == "usage_usage":
                if data.get("usage_reported") and all(valid(data.get(k)) for k in TOKEN_FIELDS[:2]):
                    call["tokens"] = {k: data[k] for k in TOKEN_FIELDS if valid(data.get(k))}
                call["length"] = data.get("finish_reason") == "length"
            elif key == "events_response":
                elapsed = data.get("elapsed_seconds")
                if isinstance(elapsed, (float, int)) and math.isfinite(elapsed) and elapsed >= 0:
                    call["seconds"] = elapsed
            elif key == "payloads_request" and phase == "unbatched":
                call["kind"] = unbatched_kind(data.get("body"))
            elif key == "payloads_request" and phase == "first" and count:
                body = data.get("body")
                if isinstance(body, dict):
                    call["parts"] = analyze(body, count)
    return calls


def summarize_calls(calls, issues, count):
    stages = {name: Counter(requests=0, receipts=0, input_tokens=0, output_tokens=0) for name in STAGES}
    parts, latency, models, langs = Counter(), [], set(), set()
    unbatched = defaultdict(Counter)
    for call in calls.values():
        phase = call["stage"]
        section = stages[phase]
        section["requests"] += 1
        if phase == "unbatched":
            kind = unbatched[call.get("kind", "unclassified")]
            kind["requests"] += 1
            kind.update(call.get("tokens", {}))
        if phase == "unknown":
            issues["unknown_attempt"] += 1
        models.add(call["model"])
        if "language" in call:
            langs.add(call["language"])
        for side in ("request", "response"):
            if not any(call.get(f"{stream}_{side}") for stream in ("events", "payloads")):
                issues["missing_" + side] += 1
        if "events_error" in call:
            section["errors"] += 1
        if "tokens" in call:
            section["receipts"] += 1
            section.update(call["tokens"])
            for k in call["tokens"]:
                section[k + "_samples"] += 1
        else:
            issues["missing_usage"] += 1
        if call.get("length"):
            section["length_stops"] += 1
        if phase in ("first", "retry") and "seconds" in call:
            latency.append(call["seconds"])
        if phase == "first" and count:
            parts.update(call.get("parts", {}))
            if not call.get("parts", {}).get("parsed_batches"):
                issues["unparsed_first_prompt"] += 1
    total = Counter()
    for value in stages.values():
        total.update(value)
    latency.sort()
    return dict(stages=stages, totals=total, prompts=parts if count else None,
                providers=sorted({c["provider"] for c in calls.values()}), unbatched=dict(unbatched),
                languages=sorted(langs), models=sorted(models), timed_batches=len(latency),
                latency_median_s=median(latency) if latency else None,
                latency_p95_s=latency[math.ceil(.95 * len(latency)) - 1] if latency else None)


def _timestamp(value):
    # Python 3.10 requires an explicit UTC offset for ISO timestamps ending in Z.
    return datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)


def audit_task(folder, count=None):
    meta_file = folder / "task.json"
    if linked(folder) or linked(meta_file):
        raise ValueError("Unsafe input")
    raw = meta_file.read_bytes()
    meta = json.loads(raw.decode("utf-8-sig"))
    if meta["id"] != folder.name or not re.fullmatch(r"[\w-]{1,128}", folder.name):
        raise ValueError("Task identity mismatch")
    manifest = {"task.json": hashlib.sha256(raw).hexdigest()}
    issues, rows, origins = Counter(), Counter(), Counter()
    calls = collect_requests(folder, count, issues, manifest)
    result = summarize_calls(calls, issues, count)
    corpus = []
    for row in read_rows(folder / "texts.jsonl", issues, manifest):
        data = row["data"]
        if row["event"] == "batch_result":
            rows["result_batches"] += 1
            sources = data.get("sources", [])
            rows["submitted"] += len(sources)
            if len(sources) != len(data.get("parsed_translations", [])):
                issues["result_length_mismatch"] += 1
            for s in sources:
                corpus.append(hashlib.sha256(s.encode("utf-8")).digest())
        elif row["event"] == "entries_written":
            for e in data["entries"]:
                origins[safe_label(e.get("origin"))] += 1
        elif row["event"] in ("entry_repaired", "single_translation"):
            rows[row["event"]] += 1
    if rows["result_batches"] != result["stages"]["first"]["requests"]:
        issues["batch_count_mismatch"] += 1
    if not calls:
        issues["no_requests"] += 1
    rows["result_write_gap"] = rows["submitted"] - origins["model"] - origins["source_fallback"]
    if rows["result_write_gap"] and meta["status"] == "completed":
        issues["row_count_mismatch"] += 1
    if count and result["prompts"]["source_rows"] != rows["submitted"]:
        issues["prompt_row_mismatch"] += 1
    seconds = None
    if meta.get("ended_at") and meta.get("started_at"):
        seconds = round((_timestamp(meta["ended_at"]) - _timestamp(meta["started_at"])).total_seconds(), 3)
    sizes = {file: (folder / file).stat().st_size for file in manifest}
    result.update(id=folder.name, status=safe_label(meta["status"]), seconds=seconds, stream_bytes=sizes,
                  issues=issues, rows=rows, origins=origins, manifest=manifest,
                  corpus_sha256=hashlib.sha256(b"".join(sorted(corpus))).hexdigest() if corpus else None)
    return result


def summary(tasks):
    total, rows, parts, origins = Counter(), Counter(), Counter(), Counter()
    stages = {k: Counter() for k in STAGES}
    for task in tasks:
        total.update(task["totals"])
        rows.update(task["rows"])
        parts.update(task["prompts"] or {})
        origins.update(task["origins"])
        for k in STAGES:
            stages[k].update(task["stages"][k])
    eligible = [t for t in tasks if t["status"] == "completed" and not t["issues"]
                and t["origins"].get("model") and t["totals"]["requests"] == t["totals"]["receipts"]]
    n = sum(t["origins"]["model"] for t in eligible)
    rates = {k: round(1000 * sum(t["totals"].get(k, 0) for t in eligible) / n, 2)
             for k in ("input_tokens", "output_tokens", "requests")} if n else None
    if n and all(t["seconds"] is not None for t in eligible):
        rates["task_seconds"] = round(1000 * sum(t["seconds"] for t in eligible) / n, 2)
    return dict(tasks=len(tasks), totals=total, stages=stages, rows=rows, origins=origins,
                prompts=parts or None, normalized_tasks=len(eligible), normalized_rows=n,
                per_1000_model_rows=rates)
