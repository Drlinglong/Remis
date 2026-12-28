"""Build review evidence from the current proofreading view. No I/O."""
import hashlib
import json
import re
from collections import Counter, defaultdict


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def position(row):
    return row["key"], row["occurrence"]


def dependencies(key, source, target):
    names = set(re.findall(r"\$([\w.-]+)(?:\|[^$]*)?\$", source + "\n" + target))
    names.add(key[:-5] if key.endswith("_desc") else key + "_desc")
    event = re.fullmatch(r"(.+\.\d+)\.[^.]+", key)
    if event:
        names.update(event[1] + "." + suffix for suffix in "tdfTDF")
    return sorted(names - {key})


def base(key):
    return re.sub(r":\d*$", "", key)


def event_group(key):
    match = re.fullmatch(r"(.+\.\d+)\.[^.]+", key)
    return match[1] if match else None


def evidence(project, file, document):
    by_key = defaultdict(list)
    for row in document["rows"]:
        by_key[base(row["key"])].append(digest([row["source"], row["target"]]))
    groups = defaultdict(dict)
    for name, values in by_key.items():
        if group := event_group(name):
            groups[group][name] = values
    signatures = {group: digest(members) for group, members in groups.items()}
    for row in document["rows"]:
        key = base(row["key"])
        refs = dependencies(key, row["source"], row["target"])
        context = [project, file, document.get("language"), position(row), signatures.get(event_group(key)),
                   by_key[key] if len(by_key[key]) > 1 else None,
                   [(name, by_key.get(name)) for name in refs]]
        fingerprint = ".".join(map(digest, (row["source"], row["target"], context)))
        external = set(re.findall(r"\$([\w.-]+)(?:\|[^$]*)?\$", row["source"] + "\n" + row["target"]))
        yield dict(row, event_group=event_group(key), fingerprint=fingerprint, dependencies=[k for k in refs if k in by_key],
                   unresolved_references=sorted(external - by_key.keys()))


def stale_reason(before, after):
    if not before:
        return "unreviewed"
    if before == after:
        return None
    for label, old, new in zip(("source", "target", "context"), before.split("."), after.split(".")):
        if old != new:
            return label
    return "changed"


# Preserve game syntax and line boundaries. Variable order may change within a scope.
_TOKEN = re.compile(r"\$[^$\r\n]+\$|\[[^\[\]\r\n]+\]|@[\w.-]+!|#[\w.-]+;?|\#\!|§.|\\[nrt]|[\n\r]|[#$@\[\]§]|\\|<[^<>\n]+>|{[^{}\n]+}|%\d*\$?[a-zA-Z]")


def structure(text):
    tags, values, scope = [], Counter(), []
    for token in _TOKEN.findall(text):
        if token.startswith("#"):
            tags.append(token)
            if token == "#!" and scope:
                scope.pop()
            else:
                scope.append(token)
        else:
            values[tuple(scope), token] += 1
    return tags, values


def highlight_spans(text):
    return re.findall(r"#[\w.-]+;?\s*(.*?)#!", text, re.S)


_CURLY_QUOTES = re.compile(r"[“”‘’]")


def _balanced_curly_quotes(text):
    closing = {"“": "”", "‘": "’"}
    expected = []
    for mark in _CURLY_QUOTES.findall(text):
        if mark in closing:
            expected.append(closing[mark])
        elif not expected or expected.pop() != mark:
            return False
    return not expected


def preserves_quotes(before, after, *, allow_repairs=False):
    # These are decoded values. patch_text escapes them once at serialization.
    marks = re.findall(r'["“”]', before)
    even_straight_quotes = marks.count('"') % 2 == 0
    if marks == re.findall(r'["“”]', after) and even_straight_quotes:
        return True
    if not allow_repairs:
        return False
    if before.startswith("\ufeff") and after == before[1:]:
        return True
    # Compare the text between quote marks, keeping every mark in its original position.
    return (even_straight_quotes
            and _CURLY_QUOTES.split(before) == _CURLY_QUOTES.split(after)
            and _balanced_curly_quotes(after))


def block_reason(item, row, document, candidates):
    if item["stale"]:
        return "stale"
    if document["write_blocked"]:
        return "document_blocked"
    if row.get("protected"):
        return "protected"
    if item["status"] not in ("pending", "accepted"):
        return "status"
    if item["category"] not in ("translation", "format"):
        return "category"
    edit = item["replacement"]
    if not edit or not edit.strip() or edit == row["target"]:
        return "no_replacement"
    if len(candidates[position(item)]) > 1:
        return "conflict"
    if (not row["target"].strip() or structure(edit) != structure(row["source"])
            or re.search(r'[\x00-\x1f\u2028\u2029\ufeff]', edit)
            or not preserves_quotes(row["target"], edit, allow_repairs=item["category"] == "format")):
        return "unsafe_format"
    return None


def build_plan(project, file, document, stored):
    rows = list(evidence(project, file, document))
    current = {position(r): r for r in rows}
    receipts = {position(r): r for r in stored["receipts"]}
    findings = stored["findings"]
    active, candidates = set(), defaultdict(set)
    for item in findings:
        pos = position(item)
        row = current.get(pos)
        item["stale"] = (not row or item["fingerprint"] != row["fingerprint"]
                         or receipts.get(pos, {}).get("fingerprint") != item["fingerprint"])
        if not item["stale"]:
            active.add(pos)
            if item["replacement"] and item["status"] in ("pending", "accepted"):
                candidates[pos].add(item["replacement"])
    for item in findings:
        reason = block_reason(item, current.get(position(item)), document, candidates)
        item.update(eligible=reason is None, blocked_reason=reason)

    counts = Counter()
    for row in rows:
        pos = position(row)
        receipt = receipts.get(pos, {})
        why = stale_reason(receipt.get("fingerprint"), row["fingerprint"])
        state = ("unreviewed" if why == "unreviewed" else "stale") if why else (
            "flagged" if pos in active else "clean")
        row.update(state=state, reason=why, reviewer=receipt.get("reviewer"),
                   source_spans=highlight_spans(row["source"]), target_spans=highlight_spans(row["target"]))
        counts[state] += 1
    reviewed = counts["clean"] + counts["flagged"]
    coverage = dict(total=len(rows), reviewed=reviewed, clean=counts["clean"], flagged=counts["flagged"],
                    stale=counts["stale"], remaining=len(rows) - reviewed, unreviewed=counts["unreviewed"],
                    removed=len(receipts.keys() - current.keys()), unpaired=document.get("unpaired_count", 0))
    revision = document["revision"]
    return dict(revision=revision, language=document.get("language"), entries=rows, coverage=coverage,
                findings=findings, write_blocked=document["write_blocked"],
                plan_id=digest([project, file, revision, rows, findings, document["write_blocked"]]))
