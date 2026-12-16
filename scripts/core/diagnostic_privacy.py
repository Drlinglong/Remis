"""Filter diagnostic copies only. Never transform model inputs or project text."""
import re

_SECRET_FIELD = re.compile(
    r"api[_ -]?key|access[_ -]?key|secret|passw(?:or)?d|authorization|auth[_ -]?token|"
    r"cookie|headers?|credentials?|proxy|http_options|private[_ -]?key|"
    r"^(?:auth|key|token|user(?:name)?|organization|account|session|base_url)$|"
    r"(?:api|access|refresh|session|bearer|id)[_-]?token|(?:^|[-_])token$|"
    r"^bearer$|^user[_-]?id$|^extra_query$", re.I
)
_FILTERS = (
    (re.compile(r"(?i)\b(?:https?|socks[45]h?)://[^\s<>\"']+"), "[url]"),
    (re.compile(r"(?i)(?:[a-z]:|(?<!\w))[/\\]+(?:users|home|documents and settings)[/\\]+[^/\\\r\n\"<>]+"), "[home]"),
    (re.compile(r"""(?i)(?:authorization|cookie|x-api-key)["']?\s*[:=]\s*[^\r\n]+"""), "[credential]"),
    (re.compile(r"""(?ix)\b(?:api[_ -]?key|token|password|secret|(?:api|access|refresh|auth)[_-]?token)
                    ["']?\s*[:=]\s*["']?[^\s,"';&}]+"""), "[credential]"),
    (re.compile(r"(?i)\bbearer\s+[\w.+/=-]+"), "[credential]"),
    (re.compile(r"\b(?:sk-|rk-|gh[pousr]_|github_pat_|AIza|xox[baprs]-)[\w.-]+"), "[credential]"),
    (re.compile(r"\beyJ[\w-]+\.[\w-]+\.[\w-]+"), "[credential]"),
    (re.compile(r"(?<![\w.+-])[\w.+-]{1,128}@[\w.-]{1,255}\.\w+"), "[email]"),
)


def _filter_text(value):
    for pattern, replacement in _FILTERS:
        value = pattern.sub(replacement, value)
    return value


def scrub(value):
    if isinstance(value, dict):
        return {_filter_text(key): scrub(item) for key, item in value.items()
                if isinstance(key, str) and not _SECRET_FIELD.search(key)}
    if isinstance(value, (list, tuple)):
        return [scrub(item) for item in value]
    if isinstance(value, str):
        return _filter_text(value)
    if isinstance(value, (int, float, bool)) or value is None:
        return value
    # Never stringify SDK clients, configuration objects or exceptions.
    return "[omitted]"
