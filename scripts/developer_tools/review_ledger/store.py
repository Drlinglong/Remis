"""Persist imported evidence and independent human decisions."""

import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

CATEGORIES = ("translation", "format", "upstream", "uncertain", "style")
IMPACTS = ("high", "medium", "low")
DECISIONS = ("accepted", "dismissed", "deferred")
APPLICATION_ID = 0x524D4C47
SCHEMA_VERSION = 1
MAX_SQLITE_INTEGER = 2**63 - 1

SCHEMA = """
CREATE TABLE revisions (
    id INTEGER PRIMARY KEY,
    project TEXT NOT NULL,
    locale TEXT NOT NULL,
    revision TEXT NOT NULL,
    UNIQUE (project, locale, revision)
);
CREATE TABLE entries (
    id INTEGER PRIMARY KEY,
    project TEXT NOT NULL,
    locale TEXT NOT NULL,
    file TEXT NOT NULL,
    key TEXT NOT NULL,
    occurrence INTEGER NOT NULL,
    generation INTEGER NOT NULL DEFAULT 0,
    snapshot_id INTEGER REFERENCES snapshots(id),
    revision_id INTEGER REFERENCES revisions(id),
    UNIQUE (project, locale, file, key, occurrence)
);
CREATE TABLE snapshots (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES entries(id),
    digest BLOB NOT NULL,
    source TEXT NOT NULL,
    target TEXT NOT NULL,
    context TEXT NOT NULL,
    UNIQUE (entry_id, digest)
);
CREATE TABLE evidence (
    id INTEGER PRIMARY KEY,
    snapshot_id INTEGER NOT NULL REFERENCES snapshots(id),
    revision_id INTEGER NOT NULL REFERENCES revisions(id),
    reviewer TEXT NOT NULL,
    UNIQUE (snapshot_id, revision_id, reviewer)
);
CREATE TABLE findings (
    id INTEGER PRIMARY KEY,
    entry_id INTEGER NOT NULL REFERENCES entries(id),
    category TEXT NOT NULL,
    reason TEXT NOT NULL,
    generation INTEGER,
    proposal_version INTEGER NOT NULL DEFAULT 0,
    observation_id INTEGER REFERENCES observations(id),
    UNIQUE (entry_id, category, reason)
);
CREATE TABLE observations (
    id INTEGER PRIMARY KEY,
    finding_id INTEGER NOT NULL REFERENCES findings(id),
    evidence_id INTEGER NOT NULL REFERENCES evidence(id),
    impact TEXT NOT NULL,
    suggestion TEXT NOT NULL,
    UNIQUE (finding_id, evidence_id, impact, suggestion)
);
CREATE TABLE decisions (
    id INTEGER PRIMARY KEY,
    finding_id INTEGER NOT NULL REFERENCES findings(id),
    generation INTEGER NOT NULL,
    revision_id INTEGER NOT NULL REFERENCES revisions(id),
    observation_id INTEGER NOT NULL REFERENCES observations(id),
    proposal_version INTEGER NOT NULL,
    status TEXT NOT NULL,
    reason TEXT NOT NULL,
    decided_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);
CREATE INDEX decisions_by_finding ON decisions(finding_id, id);
"""


class LedgerError(ValueError):
    """Input or database cannot be used as a review ledger."""


def _text(record, field, label, allow_blank=False):
    value = record.get(field)
    if not isinstance(value, str) or (not allow_blank and not value.strip()):
        raise LedgerError(f"{label}.{field} must be a {'string' if allow_blank else 'nonblank string'}")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise LedgerError(f"{label}.{field} contains an invalid Unicode character") from error
    return value


def _objects(record, field, label):
    items = record.get(field)
    if not isinstance(items, list):
        raise LedgerError(f"{label}.{field} must be a list")
    for index, item in enumerate(items, start=1):
        item_label = f"{label}.{field}[{index}]"
        if not isinstance(item, dict):
            raise LedgerError(f"{item_label} must be an object")
        yield item, item_label


def _validate_finding(item, label):
    category = _text(item, "category", label)
    impact = _text(item, "impact", label)
    if category not in CATEGORIES:
        raise LedgerError(f"{label}.category must be one of {', '.join(CATEGORIES)}")
    if impact not in IMPACTS:
        raise LedgerError(f"{label}.impact must be one of {', '.join(IMPACTS)}")
    return {
        "category": category,
        "impact": impact,
        "reason": _text(item, "reason", label),
        "suggestion": _text(item, "suggestion", label, allow_blank=True),
    }


def _validate_entry(item, label):
    occurrence = item.get("occurrence")
    if type(occurrence) is not int or not 1 <= occurrence <= MAX_SQLITE_INTEGER:
        raise LedgerError(f"{label}.occurrence must be a positive SQLite integer")
    return {
        "file": _text(item, "file", label),
        "key": _text(item, "key", label),
        "occurrence": occurrence,
        "source": _text(item, "source", label, allow_blank=True),
        "target": _text(item, "target", label, allow_blank=True),
        "context": _text(item, "context", label, allow_blank=True) if "context" in item else "",
        "findings": [_validate_finding(finding, name) for finding, name in _objects(item, "findings", label)],
    }


def _unique_fields(pairs):
    result = {}
    for field, value in pairs:
        if field in result:
            raise LedgerError(f"duplicate JSON object field {field!r}")
        result[field] = value
    return result


def load_report(path):
    """Read and validate one UTF-8 JSON report before opening the database."""
    with path.open(encoding="utf-8-sig") as report_file:
        report = json.load(report_file, object_pairs_hook=_unique_fields)
    if not isinstance(report, dict):
        raise LedgerError("report must be an object")
    validated = {field: _text(report, field, "report") for field in ("project", "locale", "revision", "reviewer")}
    entries = [_validate_entry(item, label) for item, label in _objects(report, "entries", "report")]
    _check_evidence_consistency(entries)
    return {**validated, "entries": entries}


def _check_evidence_consistency(entries):
    locations = {}
    for entry in entries:
        location = (entry["file"], entry["key"], entry["occurrence"])
        evidence = (entry["source"], entry["target"], entry["context"])
        if locations.setdefault(location, evidence) != evidence:
            raise LedgerError(f"conflicting evidence for location {location!r} in a single report")


def _verify_ledger(connection):
    application_id = connection.execute("PRAGMA application_id").fetchone()[0]
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if application_id != APPLICATION_ID:
        raise LedgerError("--db points to a database outside the review ledger")
    if version != SCHEMA_VERSION:
        raise LedgerError(f"unsupported review ledger schema version {version}")


def _connect(path, mode):
    connection = sqlite3.connect(
        f"{path.resolve().as_uri()}?mode={mode}", uri=True, isolation_level=None,
    )
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def _initialize_new_ledger(path):
    try:
        with path.open("xb"):
            pass
    except FileExistsError:
        return
    with closing(_connect(path, "rw")) as connection:
        connection.executescript(
            f"BEGIN IMMEDIATE;\n{SCHEMA}\n"
            f"PRAGMA application_id = {APPLICATION_ID};\n"
            f"PRAGMA user_version = {SCHEMA_VERSION};\nCOMMIT;"
        )


@contextmanager
def _transaction(path, *, create=False, write=False):
    if create:
        _initialize_new_ledger(path)

    with closing(_connect(path, "ro")) as read_connection:
        _verify_ledger(read_connection)
        if not write:
            read_connection.execute("BEGIN")
            yield read_connection
            return

    with closing(_connect(path, "rw")) as connection:
        _verify_ledger(connection)
        connection.execute("BEGIN IMMEDIATE")
        yield connection
        connection.commit()


def _revision_id(connection, report):
    fields = (report["project"], report["locale"], report["revision"])
    connection.execute("INSERT OR IGNORE INTO revisions (project, locale, revision) VALUES (?, ?, ?)", fields)
    return connection.execute(
        "SELECT id FROM revisions WHERE project = ? AND locale = ? AND revision = ?", fields,
    ).fetchone()["id"]


def _entry_row(connection, report, entry):
    location = (report["project"], report["locale"], entry["file"], entry["key"], entry["occurrence"])
    connection.execute(
        "INSERT OR IGNORE INTO entries (project, locale, file, key, occurrence) VALUES (?, ?, ?, ?, ?)",
        location,
    )
    return connection.execute(
        """SELECT id, generation, snapshot_id, revision_id FROM entries
        WHERE project = ? AND locale = ? AND file = ? AND key = ? AND occurrence = ?""",
        location,
    ).fetchone()


def _snapshot_id(connection, entry_id, entry):
    evidence = (entry["source"], entry["target"], entry["context"])
    digest = hashlib.sha256(json.dumps(evidence, ensure_ascii=False).encode("utf-8")).digest()
    connection.execute(
        "INSERT OR IGNORE INTO snapshots (entry_id, digest, source, target, context) VALUES (?, ?, ?, ?, ?)",
        (entry_id, digest, *evidence),
    )
    snapshot = connection.execute(
        "SELECT id, source, target, context FROM snapshots WHERE entry_id = ? AND digest = ?", (entry_id, digest),
    ).fetchone()
    if tuple(snapshot)[1:] != evidence:
        raise LedgerError("evidence digest collision")
    return snapshot["id"]


def _record_evidence(connection, snapshot_id, revision_id, reviewer):
    location = (snapshot_id, revision_id)
    previously_seen = connection.execute(
        "SELECT 1 FROM evidence WHERE snapshot_id = ? AND revision_id = ?", location,
    ).fetchone() is not None
    origin = (*location, reviewer)
    connection.execute(
        "INSERT OR IGNORE INTO evidence (snapshot_id, revision_id, reviewer) VALUES (?, ?, ?)", origin,
    )
    evidence_id = connection.execute(
        "SELECT id FROM evidence WHERE snapshot_id = ? AND revision_id = ? AND reviewer = ?", origin,
    ).fetchone()["id"]
    return evidence_id, previously_seen


def _update_current_evidence(connection, row, snapshot_id, revision_id, previously_seen):
    current_revision = row["revision_id"]
    changed = row["snapshot_id"] != snapshot_id
    if current_revision is not None:
        if revision_id < current_revision or (changed and revision_id == current_revision and previously_seen):
            return None
    generation = row["generation"] + int(changed)
    connection.execute(
        "UPDATE entries SET generation = ?, snapshot_id = ?, revision_id = ? WHERE id = ?",
        (generation, snapshot_id, revision_id, row["id"]),
    )
    return generation


def _record_finding(connection, entry_id, evidence_id, generation, finding):
    identity = (entry_id, finding["category"], finding["reason"])
    connection.execute("INSERT OR IGNORE INTO findings (entry_id, category, reason) VALUES (?, ?, ?)", identity)
    row = connection.execute(
        """SELECT f.id, f.observation_id, o.impact, o.suggestion FROM findings AS f
        LEFT JOIN observations AS o ON o.id = f.observation_id
        WHERE f.entry_id = ? AND f.category = ? AND f.reason = ?""",
        identity,
    ).fetchone()
    recorded = connection.execute(
        "INSERT OR IGNORE INTO observations (finding_id, evidence_id, impact, suggestion) VALUES (?, ?, ?, ?)",
        (row["id"], evidence_id, finding["impact"], finding["suggestion"]),
    )
    if recorded.rowcount and (generation is not None or row["observation_id"] is None):
        proposal_changed = (row["impact"], row["suggestion"]) != (finding["impact"], finding["suggestion"])
        connection.execute(
            """UPDATE findings
            SET generation = ?, observation_id = ?, proposal_version = proposal_version + ? WHERE id = ?""",
            (generation, recorded.lastrowid, int(proposal_changed), row["id"]),
        )


def import_report(path, report):
    with _transaction(path, create=True, write=True) as connection:
        revision_id = _revision_id(connection, report)
        for entry in report["entries"]:
            row = _entry_row(connection, report, entry)
            snapshot_id = _snapshot_id(connection, row["id"], entry)
            evidence_id, known = _record_evidence(connection, snapshot_id, revision_id, report["reviewer"])
            generation = _update_current_evidence(connection, row, snapshot_id, revision_id, known)
            for finding in entry["findings"]:
                _record_finding(connection, row["id"], evidence_id, generation, finding)


def decide(path, finding_id, status, reason):
    if status not in DECISIONS:
        raise LedgerError(f"decision must be one of {', '.join(DECISIONS)}")
    _text({"reason": reason}, "reason", "decision")
    if type(finding_id) is not int or not 1 <= finding_id <= MAX_SQLITE_INTEGER:
        raise LedgerError("finding id must be a positive SQLite integer")
    with _transaction(path, write=True) as connection:
        current = connection.execute(
            """SELECT e.generation, e.revision_id, f.observation_id, f.proposal_version
            FROM findings AS f JOIN entries AS e ON e.id = f.entry_id WHERE f.id = ?""",
            (finding_id,),
        ).fetchone()
        if current is None:
            raise LedgerError(f"finding {finding_id} does not exist")
        connection.execute(
            """INSERT INTO decisions
            (finding_id, generation, revision_id, observation_id, proposal_version, status, reason)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (finding_id, *current, status, reason),
        )


_REPORT_SQL = """
SELECT f.id, e.file, e.key, e.occurrence, s.source, s.target, s.context,
       f.category, o.impact, f.reason, o.suggestion, r.revision,
       ev.reviewer, origin.revision AS observation_revision,
       observed.source AS observed_source, observed.target AS observed_target,
       observed.context AS observed_context,
       f.generation IS NOT e.generation AS stale
FROM entries AS e
JOIN findings AS f ON f.entry_id = e.id
JOIN snapshots AS s ON s.id = e.snapshot_id
JOIN revisions AS r ON r.id = e.revision_id
JOIN observations AS o ON o.id = f.observation_id
JOIN evidence AS ev ON ev.id = o.evidence_id
JOIN revisions AS origin ON origin.id = ev.revision_id
JOIN snapshots AS observed ON observed.id = ev.snapshot_id
WHERE e.project = ? AND e.locale = ?
ORDER BY e.file, e.key, e.occurrence, f.id
"""

_ORIGINS_SQL = """
SELECT f.id AS finding_id, r.revision, ev.reviewer, o.impact, o.suggestion
FROM entries AS e
JOIN findings AS f ON f.entry_id = e.id
JOIN observations AS o ON o.finding_id = f.id
JOIN evidence AS ev ON ev.id = o.evidence_id
JOIN revisions AS r ON r.id = ev.revision_id
WHERE e.project = ? AND e.locale = ?
ORDER BY o.id
"""

_DECISIONS_SQL = """
SELECT d.finding_id, d.status, d.reason, d.decided_at, r.revision,
       o.impact, o.suggestion, ev.reviewer,
       d.generation = e.generation AND d.proposal_version = f.proposal_version AS current
FROM entries AS e
JOIN findings AS f ON f.entry_id = e.id
JOIN decisions AS d ON d.finding_id = f.id
JOIN revisions AS r ON r.id = d.revision_id
JOIN observations AS o ON o.id = d.observation_id
JOIN evidence AS ev ON ev.id = o.evidence_id
WHERE e.project = ? AND e.locale = ?
ORDER BY d.id
"""


def report_rows(path, project, locale):
    with _transaction(path) as connection:
        scope = (project, locale)
        rows = {row["id"]: dict(row) for row in connection.execute(_REPORT_SQL, scope)}
        for row in rows.values():
            row.update(status="pending", decision_reason="", stale=bool(row["stale"]), origins=[], decision_history=[])
        for origin in connection.execute(_ORIGINS_SQL, scope):
            details = dict(origin)
            rows[details.pop("finding_id")]["origins"].append(details)
        for decision in connection.execute(_DECISIONS_SQL, scope):
            details = dict(decision)
            row = rows[details.pop("finding_id")]
            details["current"] = bool(details["current"])
            row["decision_history"].append(details)
            if details["current"]:
                row.update(status=details["status"], decision_reason=details["reason"])
        return list(rows.values())
