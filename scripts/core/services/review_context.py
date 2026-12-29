"""Project approved candidates into post-edit evidence, without mutating live receipts."""

from scripts.core.services.review_policy import digest, evidence, position


def receipt_rows(entries):
    return [{field: row[field] for field in ("key", "occurrence", "fingerprint")} for row in entries]


def _signature(rows):
    return digest([(position(row), row["fingerprint"]) for row in rows])


def simulate(project, file, document, plan, ids):
    """Bind the complete eligible selection to the exact post-edit document."""
    choices = {item["id"]: item for item in plan["findings"] if item["eligible"]}
    if not choices or sorted(ids) != sorted(choices):
        raise ValueError("incomplete_selection")
    edits = {position(item): item["replacement"] for item in choices.values()}
    before = {position(row): row for row in plan["entries"]}
    projected = dict(document, rows=[
        dict(row, target=edits.get(position(row), row["target"])) for row in document["rows"]
    ])
    rows = list(evidence(project, file, projected))
    affected = []
    for row in rows:
        old = before[position(row)]
        if old["fingerprint"] != row["fingerprint"]:
            affected.append(dict(row, previous_target=old["target"],
                                 change="target" if position(row) in edits else "context"))
    positions = {position(row) for row in affected}
    for item in plan["findings"]:
        if (not item["stale"] and item["id"] not in choices and position(item) in positions
                and item["status"] not in ("dismissed", "applied")):
            raise ValueError("unresolved_context")
    signature = _signature(rows)
    return {
        "plan_id": plan["plan_id"], "ids": sorted(ids),
        "preview_id": digest(["context-v1", plan["plan_id"], sorted(ids), signature]),
        "signature": signature, "changed": len(edits), "related": len(affected) - len(edits),
        "entries": affected,
    }


def matches(preview, confirmation):
    if not confirmation or preview["preview_id"] != confirmation["preview_id"]:
        return False
    return sorted(receipt_rows(preview["entries"]), key=position) == sorted(confirmation["entries"], key=position)


def verified_readback(project, file, actual, preview):
    return not actual["write_blocked"] and _signature(evidence(project, file, actual)) == preview["signature"]


def attach_confirmation(project, file, doc, plan, confirmation):
    plan["context_review"] = None
    if confirmation:
        ids = [item["id"] for item in plan["findings"] if item["eligible"]]
        if not ids:
            return plan
        try:
            preview = simulate(project, file, doc, plan, ids)
        except ValueError:
            return plan
        if matches(preview, confirmation):
            plan["context_review"] = dict(changed=preview["changed"], related=preview["related"],
                                          reviewer=confirmation["reviewer"])
    return plan
