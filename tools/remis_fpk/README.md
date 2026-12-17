# Remis FLPK reader

`remis-fpk` is a standalone, read-only parser and safe extractor for the
observed Surviving Mars FLPK version 1 archive profiles. It validates raw files
and chunked Zstandard files with 1 KiB or 256 KiB blocks. It preserves empty
raw files with offsets from the end of the index through EOF, inclusive, and
rejects overlapping nonempty payloads.
It never executes Lua or modifies the input archive.

Install from this directory with `python -m pip install .`. Then run
`remis-fpk list ModContent.fpk` to validate and print a JSON inventory. The
inventory reports the archive SHA-256. Extract only to a path that does not
already exist, and pin the input hash:

```text
remis-fpk extract ModContent.fpk unpacked-mod --expected-sha256 <sha256-from-list>
```

Python callers can use `inspect_archive(path)` and
`extract_archive(path, destination, expected_sha256=...)` from
`tools.remis_fpk`. Extraction writes a new sibling staging directory and
renames it into the requested destination only after every file is written.
The default per-file and total decoded-output caps are both 128 MiB. The reader
checks the raw or declared decompressed size against the remaining total before
copying or decoding each payload. In the Python API, `ArchiveLimits(file_bytes=None)`
disables the separate per-file cap while retaining the finite total output cap.
See [FORMAT.md](FORMAT.md) for format details and limits.

## Updating the bundled reader

[Drlinglong/remis-fpk](https://github.com/Drlinglong/remis-fpk) is the canonical
source and uses the `remis_fpk` import name. The bundled copy retains
`tools.remis_fpk` for Remis callers. Make reader changes upstream, then run the
following from the Remis repository root with the standalone checkout as a
sibling directory.

```console
python scripts/developer_tools/sync_remis_fpk.py --source ../remis-fpk --update
```

Run the same script without arguments to verify the pinned bundled content
offline.

```console
python scripts/developer_tools/sync_remis_fpk.py
```

The update imports the six shared files from the standalone repository's clean
Git HEAD. It leaves this README and the Remis-specific packaging metadata alone.
Review the resulting diff, run the FLPK tests and commit the files together
with `upstream.json`. Resolve any local changes before running the update.

The **Remis FPK sync** workflow compares the copy with its pinned upstream
commit on relevant pull requests and pushes to main. On Mondays and manual
runs it also checks upstream main. A failed comparison names changed files
without changing this checkout. To reproduce it locally, fetch and check out
the latest standalone main, then run:

```console
python scripts/developer_tools/sync_remis_fpk.py --source ../remis-fpk --latest
python -m pytest -q tests/test_remis_fpk.py tests/test_sync_remis_fpk.py
```
