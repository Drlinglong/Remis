"""Frozen stratified samples and transactional review records for the local audit CLI."""

import hashlib
import json
import math
import secrets
from collections import Counter
from contextlib import closing, contextmanager
from decimal import Decimal
from fractions import Fraction
from heapq import nsmallest
import sqlite3

from scripts.utils.validation_issue_identity import issue_is_active


STRATA = ("released", "flagged")
OUTCOMES = ("confirmed_issue", "reasonable_variation", "undetermined", "no_issue")
CAP = 500
SCHEMA = """
CREATE TABLE IF NOT EXISTS audit (
    singleton INTEGER PRIMARY KEY CHECK (singleton = 1),
    configuration TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sample (
    position INTEGER PRIMARY KEY,
    id TEXT NOT NULL UNIQUE,
    entry TEXT NOT NULL,
    review TEXT
);
"""


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def fingerprint(value):
    return hashlib.sha256(encode(value).encode("utf-8")).hexdigest()


def require_text(value, name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonempty string")
    return value


def validated_entries(entries):
    if not isinstance(entries, list):
        raise ValueError("Expected a complete list of entry records")
    seen = set()
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("Invalid entry record")
        locator = [require_text(entry.get(field), field) for field in ("target_language", "file", "key")]
        line = entry.get("line_number")
        if type(line) is not int or line < 1:
            raise ValueError("line_number must be a positive integer")
        for field in ("source", "translation", "context"):
            if not isinstance(entry.get(field, "" if field == "context" else None), str):
                raise ValueError(f"{field} must be text")
        if entry.get("stratum") not in STRATA:
            raise ValueError("Each entry must have a verified released or flagged system stratum")
        marks = entry.get("system_marks")
        if not isinstance(marks, list):
            raise ValueError("system_marks must be an array")
        active = False
        for mark in marks:
            if not isinstance(mark, dict):
                raise ValueError("Invalid system mark")
            require_text(mark.get("code"), "system mark code")
            require_text(mark.get("status"), "system mark status")
            is_active = mark.get("active", issue_is_active(mark))
            if type(is_active) is not bool:
                raise ValueError("System mark active state must be boolean")
            active = active or is_active
        if (entry["stratum"] == "flagged") != active:
            raise ValueError("System marks and stratum disagree")
        identity = fingerprint([*locator, line])
        if identity in seen:
            raise ValueError("Duplicate language/file/key/line in the audit population")
        seen.add(identity)
        yield identity, {**entry, "system_marks": sorted(marks, key=encode)}


def percentage(value):
    value = Decimal(value)
    if not value.is_finite() or not 0 <= value <= 100:
        raise ValueError("Percentages must be between 0 and 100")
    return value


def plan_sample(entries, seed, settings):
    selected = []
    statistics = {}
    for stratum in STRATA:
        population = [(identity, entry) for identity, entry in entries if entry["stratum"] == stratum]
        size = len(population)
        rate = percentage(settings[f"{stratum}_percent"])
        minimum = settings["released_minimum"] if stratum == "released" else 0
        requested = max(minimum, math.ceil(size * Fraction(rate) / 100))
        count = min(size, CAP, requested)
        group_sample = nsmallest(
            count, population, key=lambda item: (fingerprint([seed, stratum, item[0]]), item[0])
        )
        selected.extend(group_sample)
        statistics[stratum] = {
            "population": size,
            "requested_percent": str(rate),
            "requested_count": requested,
            "sampled": count,
            "sampling_rate": (count / size) if size else None,
            "cap_applied": min(size, requested) > CAP,
            "cap": CAP,
        }
    selected.sort(key=lambda item: (fingerprint([seed, "batch-order", item[0]]), item[0]))
    return selected, statistics


@contextmanager
def database(path, *, create=False):
    mode = "rwc" if create else "rw"
    with closing(sqlite3.connect(f"{path.resolve().as_uri()}?mode={mode}", uri=True)) as connection:
        with connection:
            if create:
                connection.executescript(SCHEMA)
            yield connection


def freeze(path, identity, snapshot, settings, seed=None):
    for field in ("project_id", "job_id", "version"):
        if snapshot.get(field) != identity[field]:
            raise ValueError(f"Snapshot {field} does not match the requested audit")
    scope = snapshot.get("scope")
    if not isinstance(scope, dict) or not scope:
        raise ValueError("Snapshot must document its output and system-status coverage")
    entries = sorted(validated_entries(snapshot.get("entries")))
    if settings["released_minimum"] < 0 or settings["batch_size"] < 1:
        raise ValueError("Minimum must be nonnegative and batch size must be positive")
    settings = {**settings, **{f"{name}_percent": str(percentage(settings[f"{name}_percent"]))
                               for name in STRATA}}
    configuration = {
        **identity,
        "snapshot": fingerprint([scope, entries]),
        "scope": scope,
        "settings": settings,
        "sampling_method": "seeded-sha256-rank-v1",
    }
    with database(path, create=True) as connection:
        connection.execute("BEGIN IMMEDIATE")
        existing = connection.execute("SELECT configuration FROM audit").fetchone()
        if existing:
            saved = json.loads(existing[0])
            if any(saved[key] != value for key, value in configuration.items()) or (
                seed is not None and saved["seed"] != seed
            ):
                raise ValueError("Audit already frozen with different inputs. Resume it or use a new audit ID.")
            return
        configuration["seed"] = seed if seed is not None else secrets.token_hex(16)
        selected, configuration["strata"] = plan_sample(entries, configuration["seed"], settings)
        connection.execute("INSERT INTO audit VALUES (1, ?)", (encode(configuration),))
        connection.executemany(
            "INSERT INTO sample (position, id, entry) VALUES (?, ?, ?)",
            ((position, sample_id, encode(entry)) for position, (sample_id, entry) in enumerate(selected)),
        )


def load_configuration(connection):
    row = connection.execute("SELECT configuration FROM audit").fetchone()
    if row is None:
        raise ValueError("Audit has not been initialized")
    return json.loads(row[0])


def pending(path, batch):
    if batch < 1:
        raise ValueError("Batch numbers start at 1")
    with database(path) as connection:
        configuration = load_configuration(connection)
        size = configuration["settings"]["batch_size"]
        records = connection.execute(
            "SELECT id, entry FROM sample WHERE position >= ? AND position < ? AND review IS NULL ORDER BY position",
            ((batch - 1) * size, batch * size),
        )
        fields = ("target_language", "file", "key", "line_number", "source", "translation", "context")
        return {
            "audit_id": configuration["audit_id"],
            "project_id": configuration["project_id"],
            "snapshot": configuration["snapshot"],
            "batch": batch,
            "entries": [
                {"id": sample_id, **{field: entry[field] for field in fields if field in entry}}
                for sample_id, raw in records
                for entry in (json.loads(raw),)
            ],
        }


def validated_review(record):
    outcome = record.get("outcome")
    if outcome not in OUTCOMES:
        raise ValueError("Unknown review outcome")
    reason = require_text(record.get("reason"), "reason").strip()
    findings = record.get("findings", [])
    if not isinstance(findings, list) or bool(findings) != (outcome == "confirmed_issue"):
        raise ValueError("Only confirmed_issue requires one or more findings")
    categories = set()
    cleaned = []
    for item in findings:
        if not isinstance(item, dict):
            raise ValueError("Invalid finding record")
        category = require_text(item.get("category"), "category").strip().lower()
        if category in categories:
            raise ValueError("Combine findings of the same category for an entry")
        categories.add(category)
        cleaned.append({"category": category, "reason": require_text(item.get("reason"), "finding reason").strip()})
    return {"outcome": outcome, "reason": reason, "findings": sorted(cleaned, key=lambda item: item["category"])}


def record_reviews(path, payload):
    reviewer = require_text(payload.get("reviewer"), "reviewer").strip()
    batch = payload.get("batch")
    records = payload.get("results")
    if type(batch) is not int or batch < 1 or not isinstance(records, list) or not records:
        raise ValueError("Supply a batch number and a nonempty results array")
    seen = set()
    added = 0
    with database(path) as connection:
        connection.execute("BEGIN IMMEDIATE")
        configuration = load_configuration(connection)
        if any(payload.get(key) != configuration[key] for key in ("audit_id", "project_id", "snapshot")):
            raise ValueError("Review does not match the frozen audit")
        size = configuration["settings"]["batch_size"]
        for result in records:
            if not isinstance(result, dict):
                raise ValueError("Invalid review record")
            sample_id = require_text(result.get("id"), "sample id")
            if sample_id in seen:
                raise ValueError("Duplicate sample ID in the review payload")
            seen.add(sample_id)
            row = connection.execute("SELECT position, review FROM sample WHERE id = ?", (sample_id,)).fetchone()
            if row is None or row[0] // size + 1 != batch:
                raise ValueError("Review entry is outside the frozen batch")
            review = validated_review(result)
            if row[1] is not None:
                previous = json.loads(row[1])
                if review != previous["assessment"]:
                    raise ValueError("Conflicting review for an already recorded entry")
                continue
            saved = encode({"reviewer": reviewer, "assessment": review})
            connection.execute("UPDATE sample SET review = ? WHERE id = ?", (saved, sample_id))
            added += 1
    return added


def report(path, *, include_findings=False):
    with database(path) as connection:
        configuration = load_configuration(connection)
        counts = {stratum: Counter({name: 0 for name in (*OUTCOMES, "pending", "confirmed_semantic")})
                  for stratum in STRATA}
        evidence = []
        for sample_id, raw, review in connection.execute("SELECT id, entry, review FROM sample ORDER BY position"):
            entry = json.loads(raw)
            count = counts[entry["stratum"]]
            if review is None:
                count["pending"] += 1
                continue
            review = json.loads(review)
            assessment = review["assessment"]
            count[assessment["outcome"]] += 1
            if any(finding["category"] == "semantic" for finding in assessment["findings"]):
                count["confirmed_semantic"] += 1
            if include_findings and assessment["outcome"] in ("confirmed_issue", "undetermined"):
                evidence.append({"id": sample_id, **entry, **review})
    total = sum(group["sampled"] for group in configuration["strata"].values())
    summary = {
        **configuration,
        "batches": math.ceil(total / configuration["settings"]["batch_size"]),
        "strata": {
            name: {**configuration["strata"][name], **counts[name],
                   "reviewed": configuration["strata"][name]["sampled"] - counts[name]["pending"]}
            for name in STRATA
        },
    }
    if include_findings:
        summary["evidence"] = evidence
    return summary
