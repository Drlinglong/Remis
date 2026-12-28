"""Persist verified translation-review coverage, findings, and decisions."""

import json
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

APPLICATION_ID = 0x524D5256  # RMRV
SCHEMA_VERSION = 1
CATEGORIES = ("translation", "format", "upstream", "uncertain", "style")
IMPACTS = ("high", "medium", "low")
DECISIONS = ("accepted", "dismissed", "deferred", "applied")
MAX_SQLITE_INTEGER = 2**63 - 1

_SCHEMA = (
    """CREATE TABLE review_locations (
        id INTEGER PRIMARY KEY,
        project_id TEXT NOT NULL,
        file_id TEXT NOT NULL,
        key TEXT NOT NULL,
        occurrence INTEGER NOT NULL,
        active_receipt_id INTEGER REFERENCES review_receipts(id),
        UNIQUE (project_id, file_id, key, occurrence)
    )""",
    """CREATE TABLE review_versions (
        id INTEGER PRIMARY KEY,
        location_id INTEGER NOT NULL REFERENCES review_locations(id),
        fingerprint TEXT NOT NULL,
        UNIQUE (location_id, fingerprint)
    )""",
    """CREATE TABLE review_receipts (
        id INTEGER PRIMARY KEY,
        version_id INTEGER NOT NULL REFERENCES review_versions(id),
        reviewer TEXT NOT NULL,
        reviewed_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
        UNIQUE (version_id, reviewer)
    )""",
    """CREATE TABLE review_evidence (
        id INTEGER PRIMARY KEY,
        version_id INTEGER NOT NULL REFERENCES review_versions(id),
        source TEXT NOT NULL,
        target TEXT NOT NULL,
        context TEXT NOT NULL,
        UNIQUE (version_id, source, target, context)
    )""",
    """CREATE TABLE review_findings (
        id INTEGER PRIMARY KEY,
        evidence_id INTEGER NOT NULL REFERENCES review_evidence(id),
        category TEXT NOT NULL,
        impact TEXT NOT NULL,
        reason TEXT NOT NULL,
        suggestion TEXT NOT NULL,
        replacement TEXT
    )""",
    """CREATE UNIQUE INDEX review_finding_identity ON review_findings (
        evidence_id, category, impact, reason, suggestion,
        (replacement IS NULL), coalesce(replacement, '')
    )""",
    """CREATE TABLE review_finding_origins (
        id INTEGER PRIMARY KEY,
        finding_id INTEGER NOT NULL REFERENCES review_findings(id),
        receipt_id INTEGER NOT NULL REFERENCES review_receipts(id),
        UNIQUE (finding_id, receipt_id)
    )""",
    """CREATE TABLE review_decisions (
        id INTEGER PRIMARY KEY,
        finding_id INTEGER NOT NULL REFERENCES review_findings(id),
        status TEXT NOT NULL,
        reason TEXT NOT NULL,
        actor TEXT NOT NULL,
        decided_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
    )""",
    "CREATE INDEX review_decisions_by_finding ON review_decisions(finding_id, id)",
)

_CONTEXT_REVIEW_SCHEMA = """CREATE TABLE IF NOT EXISTS review_context_confirmations (
    project_id TEXT NOT NULL,
    file_id TEXT NOT NULL,
    preview_id TEXT NOT NULL,
    reviewer TEXT NOT NULL,
    entries_json TEXT NOT NULL,
    PRIMARY KEY (project_id, file_id)
)"""

_RECEIPTS_SQL = """
SELECT l.key, l.occurrence, v.fingerprint, r.reviewer
FROM review_locations AS l
JOIN review_receipts AS r ON r.id = l.active_receipt_id
JOIN review_versions AS v ON v.id = r.version_id
WHERE l.project_id = ? AND l.file_id = ?
ORDER BY l.key, l.occurrence
"""

_SCOPED_FINDINGS_SQL = """
FROM review_findings AS f
JOIN review_evidence AS e ON e.id = f.evidence_id
JOIN review_versions AS v ON v.id = e.version_id
JOIN review_locations AS l ON l.id = v.location_id
"""

_FINDINGS_SQL = f"""
SELECT f.id, l.key, l.occurrence, e.source, e.target, e.context, v.fingerprint,
       f.category, f.impact, f.reason, f.suggestion, f.replacement,
       coalesce(d.status, 'pending') AS status, coalesce(d.reason, '') AS decision_reason
{_SCOPED_FINDINGS_SQL}
LEFT JOIN review_decisions AS d ON d.id = (
    SELECT id FROM review_decisions WHERE finding_id = f.id ORDER BY id DESC LIMIT 1
)
WHERE l.project_id = ? AND l.file_id = ?
ORDER BY f.id
"""

_FINDING_ORIGINS_SQL = f"""
SELECT f.id, r.reviewer
{_SCOPED_FINDINGS_SQL}
JOIN review_finding_origins AS o ON o.finding_id = f.id
JOIN review_receipts AS r ON r.id = o.receipt_id
WHERE l.project_id = ? AND l.file_id = ?
ORDER BY o.id
"""

_HISTORY_SQL = f"""
SELECT d.id, d.finding_id, l.key, l.occurrence, v.fingerprint,
       d.status, d.reason, d.actor, d.decided_at
{_SCOPED_FINDINGS_SQL}
JOIN review_decisions AS d ON d.finding_id = f.id
WHERE l.project_id = ? AND l.file_id = ?
ORDER BY d.id
"""


def _text(value, name, *, allow_blank=False):
    if not isinstance(value, str) or (not allow_blank and not value.strip()):
        raise ValueError(f"{name} must be a {'string' if allow_blank else 'nonblank string'}")
    try:
        value.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ValueError(f"{name} contains invalid Unicode") from error
    return value


def _positive_integer(value, name):
    if type(value) is not int or not 1 <= value <= MAX_SQLITE_INTEGER:
        raise ValueError(f"{name} must be a positive SQLite integer")
    return value


def _validate_finding(finding):
    if not isinstance(finding, dict):
        raise ValueError("finding must be an object")
    category = finding.get("category")
    impact = finding.get("impact")
    if category not in CATEGORIES or impact not in IMPACTS:
        raise ValueError("invalid finding category or impact")
    replacement = finding.get("replacement")
    if replacement is not None:
        _text(replacement, "replacement", allow_blank=True)
    return (
        category,
        impact,
        _text(finding.get("reason"), "reason"),
        _text(finding.get("suggestion"), "suggestion", allow_blank=True),
        replacement,
    )


def _validate_entries(entries):
    if not isinstance(entries, list):
        raise ValueError("entries must be a list")
    versions = {}
    validated = []
    for entry in entries:
        if not isinstance(entry, dict) or not isinstance(entry.get("findings"), list):
            raise ValueError("entry must be an object with a findings list")
        position = (
            _text(entry.get("key"), "key"),
            _positive_integer(entry.get("occurrence"), "occurrence"),
        )
        fingerprint = _text(entry.get("fingerprint"), "fingerprint")
        if versions.setdefault(position, fingerprint) != fingerprint:
            raise ValueError("conflicting fingerprints at one position in the same review")
        evidence = tuple(_text(entry.get(field), field, allow_blank=True) for field in ("source", "target", "context"))
        findings = [_validate_finding(item) for item in entry["findings"]]
        validated.append((position, fingerprint, evidence, findings))
    return validated


def _validate_context_entries(entries):
    if not isinstance(entries, list) or not entries:
        raise ValueError("entries must be a nonempty list")
    positions = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("entry must be an object")
        key = _text(entry.get("key"), "key")
        occurrence = _positive_integer(entry.get("occurrence"), "occurrence")
        fingerprint = _text(entry.get("fingerprint"), "fingerprint")
        if (key, occurrence) in positions:
            raise ValueError("duplicate position in the context review")
        positions[key, occurrence] = fingerprint
    return [
        {"key": key, "occurrence": occurrence, "fingerprint": fingerprint}
        for (key, occurrence), fingerprint in sorted(positions.items())
    ]


def _finding_ids(ids):
    if not isinstance(ids, list) or not ids:
        raise ValueError("ids must be a nonempty list")
    return dict.fromkeys(_positive_integer(value, "finding ID") for value in ids)


def _read_context_review(db, scope):
    # This optional table is installed only when an existing v1 store needs it.
    if db is None or not db.execute(
        "SELECT 1 FROM sqlite_schema WHERE type = 'table' AND name = 'review_context_confirmations'"
    ).fetchone():
        return None
    row = db.execute(
        """SELECT preview_id, reviewer, entries_json FROM review_context_confirmations
        WHERE project_id = ? AND file_id = ?""",
        scope,
    ).fetchone()
    if row is None:
        return None
    return {"preview_id": row["preview_id"], "reviewer": row["reviewer"], "entries": json.loads(row["entries_json"])}


def _store_receipt(db, location, reviewer, fingerprint, *, activate=False):
    db.execute(
        """INSERT INTO review_locations(project_id, file_id, key, occurrence)
        VALUES (?, ?, ?, ?) ON CONFLICT (project_id, file_id, key, occurrence) DO NOTHING""",
        location,
    )
    location_id = db.execute(
        "SELECT id FROM review_locations WHERE project_id = ? AND file_id = ? AND key = ? AND occurrence = ?",
        location,
    ).fetchone()["id"]
    version = (location_id, fingerprint)
    db.execute(
        """INSERT INTO review_versions(location_id, fingerprint)
        VALUES (?, ?) ON CONFLICT (location_id, fingerprint) DO NOTHING""",
        version,
    )
    version_id = db.execute(
        "SELECT id FROM review_versions WHERE location_id = ? AND fingerprint = ?", version,
    ).fetchone()["id"]
    origin = (version_id, reviewer)
    registered = db.execute(
        """INSERT INTO review_receipts(version_id, reviewer)
        VALUES (?, ?) ON CONFLICT (version_id, reviewer) DO NOTHING""",
        origin,
    ).rowcount
    receipt_id = db.execute(
        "SELECT id FROM review_receipts WHERE version_id = ? AND reviewer = ?", origin,
    ).fetchone()["id"]
    # Submissions have been checked against the current file, including valid reversions.
    db.execute(
        """UPDATE review_locations SET active_receipt_id = ? WHERE id = ? AND (
            ? OR (SELECT version_id FROM review_receipts WHERE id = review_locations.active_receipt_id) IS NOT ?
        )""",
        (receipt_id, location_id, activate or registered, version_id),
    )
    return version_id, receipt_id


def _store_evidence(db, version_id, receipt_id, evidence, findings):
    snapshot = (version_id, *evidence)
    db.execute(
        """INSERT INTO review_evidence(version_id, source, target, context)
        VALUES (?, ?, ?, ?) ON CONFLICT (version_id, source, target, context) DO NOTHING""",
        snapshot,
    )
    evidence_id = db.execute(
        "SELECT id FROM review_evidence WHERE version_id = ? AND source = ? AND target = ? AND context = ?",
        snapshot,
    ).fetchone()["id"]
    for finding in findings:
        _store_finding(db, evidence_id, receipt_id, finding)


def _store_finding(db, evidence_id, receipt_id, finding):
    identity = (evidence_id, *finding)
    inserted = db.execute(
        """INSERT INTO review_findings(evidence_id, category, impact, reason, suggestion, replacement)
        VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT DO NOTHING""",
        identity,
    )
    finding_id = inserted.lastrowid if inserted.rowcount else db.execute(
        """SELECT id FROM review_findings WHERE evidence_id = ? AND category = ? AND impact = ?
        AND reason = ? AND suggestion = ? AND replacement IS ?""",
        identity,
    ).fetchone()["id"]
    db.execute(
        """INSERT INTO review_finding_origins(finding_id, receipt_id)
        VALUES (?, ?) ON CONFLICT (finding_id, receipt_id) DO NOTHING""",
        (finding_id, receipt_id),
    )


class ReviewStorageError(ValueError):
    """The review database could not be opened, queried, or written."""


class ReviewReceipts:
    """SQLite storage for review evidence already verified by the calling service."""

    def __init__(self, path: Path):
        self.path = Path(path).resolve()

    @contextmanager
    def _transaction(self, mode):
        try:
            if mode != "rwc" and not self.path.exists():
                yield None
                return
            if mode == "rwc":
                self.path.parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(f"{self.path.as_uri()}?mode={mode}", uri=True, timeout=10)
            with closing(connection) as db, db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA foreign_keys = ON")
                db.execute("BEGIN" if mode == "ro" else "BEGIN IMMEDIATE")
                self._verify_schema(db, create=mode == "rwc")
                yield db
        except (OSError, sqlite3.Error) as error:
            raise ReviewStorageError("cannot access the translation review database") from error

    def _verify_schema(self, db, *, create):
        application_id = db.execute("PRAGMA application_id").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if application_id == APPLICATION_ID:
            if version != SCHEMA_VERSION:
                raise ValueError(f"unsupported translation review database schema {version}")
            return
        if not (create and application_id == version == 0 and self.path.stat().st_size == 0):
            raise ValueError("database does not belong to translation review")
        for statement in _SCHEMA:
            db.execute(statement)
        db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def record(self, project_id: str, file_id: str, reviewer: str, entries: list[dict]) -> None:
        """Store verified entry receipts and any reported findings in one transaction."""
        scope = (_text(project_id, "project_id"), _text(file_id, "file_id"))
        _text(reviewer, "reviewer")
        validated = _validate_entries(entries)
        if not validated:
            return
        with self._transaction("rwc") as db:
            for position, fingerprint, evidence, findings in validated:
                version_id, receipt_id = _store_receipt(db, (*scope, *position), reviewer, fingerprint)
                if findings:
                    _store_evidence(db, version_id, receipt_id, evidence, findings)

    def read(self, project_id: str, file_id: str) -> dict:
        """Read the latest receipt per position and all distinct historical findings."""
        scope = (_text(project_id, "project_id"), _text(file_id, "file_id"))
        with self._transaction("ro") as db:
            if db is None:
                return {"receipts": [], "findings": []}
            receipts = [dict(row) for row in db.execute(_RECEIPTS_SQL, scope)]
            findings = {row["id"]: dict(row, reviewers=[]) for row in db.execute(_FINDINGS_SQL, scope)}
            for origin in db.execute(_FINDING_ORIGINS_SQL, scope):
                findings[origin["id"]]["reviewers"].append(origin["reviewer"])
            for finding in findings.values():
                finding["reviewer"] = finding["reviewers"][0]
            return {"receipts": receipts, "findings": list(findings.values())}

    def confirm_context(self, project_id: str, file_id: str, preview_id: str, reviewer: str, entries: list[dict]) -> None:
        """Keep the latest verified preview for this file until it is applied."""
        scope = (_text(project_id, "project_id"), _text(file_id, "file_id"))
        _text(preview_id, "preview_id")
        _text(reviewer, "reviewer")
        validated = _validate_context_entries(entries)
        with self._transaction("rwc") as db:
            db.execute(_CONTEXT_REVIEW_SCHEMA)
            db.execute(
                """INSERT INTO review_context_confirmations(project_id, file_id, preview_id, reviewer, entries_json)
                VALUES (?, ?, ?, ?, ?) ON CONFLICT (project_id, file_id) DO UPDATE SET
                preview_id = excluded.preview_id, reviewer = excluded.reviewer, entries_json = excluded.entries_json""",
                (*scope, preview_id, reviewer, json.dumps(validated, ensure_ascii=False)),
            )

    def context_review(self, project_id: str, file_id: str) -> dict | None:
        """Read the current preview confirmation without creating or upgrading a database."""
        scope = (_text(project_id, "project_id"), _text(file_id, "file_id"))
        with self._transaction("ro") as db:
            return _read_context_review(db, scope)

    def apply_confirmed(
        self, project_id: str, file_id: str, ids: list[int], actor: str, preview_id: str, entries: list[dict],
    ) -> None:
        """Record verified decisions and activate confirmed receipts as one SQLite change."""
        scope = (_text(project_id, "project_id"), _text(file_id, "file_id"))
        _text(actor, "decision actor")
        _text(preview_id, "preview_id")
        finding_ids = _finding_ids(ids)
        validated = _validate_context_entries(entries)
        with self._transaction("rw") as db:
            confirmed = _read_context_review(db, scope)
            if confirmed is None or confirmed["preview_id"] != preview_id or confirmed["entries"] != validated:
                raise ValueError("context review does not match the preview")
            for finding_id in finding_ids:
                self._decide_one(db, scope, finding_id, ("applied", "verified", actor))
            for entry in validated:
                location = (*scope, entry["key"], entry["occurrence"])
                _store_receipt(db, location, confirmed["reviewer"], entry["fingerprint"], activate=True)
            db.execute("DELETE FROM review_context_confirmations WHERE project_id = ? AND file_id = ?", scope)

    def decide(self, project_id: str, file_id: str, ids: list[int], status: str, reason: str, actor: str) -> None:
        """Record the scoped maintainer decision once, even if the operation is retried."""
        scope = (_text(project_id, "project_id"), _text(file_id, "file_id"))
        if status not in DECISIONS:
            raise ValueError("invalid review decision status")
        _text(reason, "decision reason", allow_blank=True)
        _text(actor, "decision actor")
        finding_ids = _finding_ids(ids)
        with self._transaction("rw") as db:
            if db is None:
                raise ValueError("finding does not belong to this project and file")
            for finding_id in finding_ids:
                self._decide_one(db, scope, finding_id, (status, reason, actor))

    @staticmethod
    def _decide_one(db, scope, finding_id, decision):
        existing = db.execute(
            f"""SELECT d.status, d.reason, d.actor
            {_SCOPED_FINDINGS_SQL}
            LEFT JOIN review_decisions AS d ON d.id = (
                SELECT id FROM review_decisions WHERE finding_id = f.id ORDER BY id DESC LIMIT 1
            )
            WHERE f.id = ? AND l.project_id = ? AND l.file_id = ?""",
            (finding_id, *scope),
        ).fetchone()
        if existing is None:
            raise ValueError("finding does not belong to this project and file")
        if tuple(existing) != decision:
            db.execute(
                "INSERT INTO review_decisions(finding_id, status, reason, actor) VALUES (?, ?, ?, ?)",
                (finding_id, *decision),
            )

    def history(self, project_id: str, file_id: str) -> list[dict]:
        """Return maintainer decisions in recorded order for this project file only."""
        scope = (_text(project_id, "project_id"), _text(file_id, "file_id"))
        with self._transaction("ro") as db:
            return [dict(row) for row in db.execute(_HISTORY_SQL, scope)] if db is not None else []
