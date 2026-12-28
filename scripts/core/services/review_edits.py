"""Shared edit semantics for local and model reviews, and per-document exclusion."""
import asyncio
from weakref import WeakValueDictionary

_locks = WeakValueDictionary()


def document_lock(project, file):
    return _locks.setdefault((project, file), asyncio.Lock())


def apply_unique_edit(text, edit):
    needle = edit["find"]
    start = text.find(needle)
    if not needle or start < 0 or text.find(needle, start + 1) >= 0:
        return text, False
    return text.replace(needle, edit["replace"], 1), True
