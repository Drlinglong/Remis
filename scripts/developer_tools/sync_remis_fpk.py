"""Verify Remis' offline FLPK copy or import a clean standalone Git revision."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile


VENDOR = Path(__file__).resolve().parents[2] / "tools" / "remis_fpk"
PACKAGE = "src/remis_fpk"
LOCK = "upstream.json"
SHARED = ("FORMAT.md", "LICENSE", "__init__.py", "__main__.py", "extraction.py", "reader.py")
LOCAL = {"README.md", "pyproject.toml", LOCK}


def git(source: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(source), *args], encoding="utf-8"
    ).strip()


def check_layout(root: Path, local: bool = False) -> None:
    if root.is_symlink() or not root.is_dir():
        raise ValueError(f"Expected package directory at {root}")
    allowed = set(SHARED) | (LOCAL if local else set())
    for path in root.iterdir():
        if path.is_symlink():
            raise ValueError(f"Unexpected symbolic link: {path}")
        if path.name in allowed and path.is_file():
            continue
        if path.is_dir() and path.name in {"__pycache__", ".pytest_cache", "build", "dist", "remis_fpk.egg-info"}:
            continue
        raise ValueError(f"Unrecognized package file: {path}. Review the shared file list.")


def read_files(root: Path) -> dict[str, str]:
    return {name: (root / name).read_text(encoding="utf-8") for name in SHARED}


def hashes(files: dict[str, str]) -> dict[str, str]:
    return {key: hashlib.sha256(value.encode("utf-8")).hexdigest() for key, value in files.items()}


def check_hashes(expected: dict, actual: dict, label: str) -> None:
    changed = sorted(k for k in set(expected) | set(actual) if expected.get(k) != actual.get(k))
    if changed:
        raise ValueError(f"{label} differs: {', '.join(changed)}. Review upstream and run --source PATH --update.")


def committed_files(source: Path, revision: str) -> dict[str, str]:
    if set(git(source, "ls-tree", "-r", "--name-only", f"{revision}:{PACKAGE}").splitlines()) != set(SHARED):
        raise ValueError("Upstream package layout changed. Review the shared file list.")
    # Import the pinned Git objects, independent of checkout filters and line endings.
    return {
        name: subprocess.check_output(
            ["git", "-C", str(source), "show", f"{revision}:{PACKAGE}/{name}"],
            encoding="utf-8",
        )
        for name in SHARED
    }


def verify_remote(vendor: Path, latest: bool) -> str:
    """Fetch objects into an isolated bare repository without checking out upstream code."""
    pinned = sync(vendor)
    origin = "https://github.com/Drlinglong/remis-fpk.git"
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp)
        git(repo, "init", "--bare", "--quiet")
        for ref in ([pinned, "refs/heads/main"] if latest else [pinned]):
            git(repo, "fetch", "--no-tags", "--depth=1", origin, ref)
            revision = git(repo, "rev-parse", "FETCH_HEAD")
            if ref == pinned and revision != pinned:
                raise ValueError("Fetched commit does not match the pin")
            check_hashes(hashes(read_files(vendor)), hashes(committed_files(repo, revision)),
                         f"Upstream {revision}")
    return pinned


def sync(vendor: Path, source: Path | None = None, update: bool = False,
         latest: bool = False) -> str:
    check_layout(vendor, local=True)
    lock = vendor / LOCK
    current = hashes(read_files(vendor))
    if not update or lock.exists():
        pinned = json.loads(lock.read_text(encoding="utf-8"))
        if not re.fullmatch("[0-9a-f]{40}", pinned["commit"]):
            raise ValueError("Invalid upstream commit")
        check_hashes(pinned["sha256"], current, "Local FLPK copy")
    if source is None:
        if update or latest:
            raise ValueError("--source must point to a standalone checkout")
        return pinned["commit"]

    source = source.resolve()
    if Path(git(source, "rev-parse", "--show-toplevel")).resolve() != source:
        raise ValueError("Use the root of the standalone Git repository")
    revision = git(source, "rev-parse", "HEAD")
    package = source / PACKAGE
    check_layout(package)
    if git(source, "status", "--porcelain", "--", PACKAGE):
        raise ValueError("Commit standalone package changes before synchronizing")
    files = committed_files(source, revision)
    if not update:
        check_hashes(current, hashes(files), f"Upstream {revision}")
        if not latest and pinned["commit"] != revision:
            raise ValueError(f"Expected upstream {pinned['commit']}, got {revision}")
        return revision

    for name, content in files.items():
        (vendor / name).write_bytes(content.encode("utf-8"))
    manifest = {"commit": revision, "sha256": hashes(files)}
    lock.write_bytes((json.dumps(manifest, indent=2) + "\n").encode("utf-8"))
    return revision


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--remote", action="store_true", help="Verify against GitHub without checkout")
    sources.add_argument("--source", type=Path, help="Local checkout of Drlinglong/remis-fpk")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--update", action="store_true", help="Import the checked-out revision")
    modes.add_argument("--latest", action="store_true", help="Compare content, ignoring unrelated commits")
    args = parser.parse_args()
    if args.remote and args.update:
        parser.error("--update requires a reviewed local checkout")
    try:
        if args.remote:
            revision = verify_remote(VENDOR, args.latest)
        else:
            revision = sync(VENDOR, args.source, args.update, args.latest)
    except (ValueError, OSError, subprocess.CalledProcessError, KeyError, TypeError) as error:
        print(f"FLPK sync failed: {error}", file=sys.stderr)
        return 1
    print(f"Verified remis-fpk {revision}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
