# Supported FLPK profiles

This reader implements the observed version 1 Surviving Mars FLPK profiles.
It is not a general-purpose implementation of every FLPK variant.

The 32-byte little-endian header contains FLPK, header size 32, version 1,
index base 32, a zero reserved word, total index bytes, root index bytes, and
alignment 4. Index records have a 6-byte offset, one-byte flags, one-byte
UTF-8 component length, four-byte stored size, component bytes, and a four-byte
trailer. Directory offsets address nested indexes relative to byte 32.

Flags 0x01 mark directories, 0x10 mark raw file payloads, and 0x30 mark the
observed ZSTD container. Raw bytes are emitted unchanged, including empty raw
files. Empty-file offsets must lie from the end of the index through EOF,
inclusive. Empty intervals do not overlap payload bytes; nonempty intervals
are still checked against the index and each other. Paths, flags, hashes,
destination checks and file-count accounting apply to empty files too.
A zero-length compressed payload or zero decompressed size remains invalid.

A ZSTD payload starts with ZSTD, raw size, and block size, followed by a table
of 32-bit chunk offsets. Exactly two block sizes are supported: 1 KiB (1024)
and 256 KiB (262144). Each chunk is one standard Zstandard frame or an
exact-length literal block. The expected chunk size and table length use the
declared supported block size. Every frame size, window, chunk boundary,
literal length and aggregate output size is checked. Unknown flags, versions,
block sizes and compression variants raise ArchiveError.

Defaults cap archives at 128 MiB, indexes at 8 MiB, each decoded file
at 128 MiB, total decoded output at 128 MiB, entries at 50,000, nesting at 16,
and Zstandard windows at 1 MiB. As each file is processed, the reader checks
the raw size or declared decompressed size against the remaining total output
budget before copying raw bytes or decoding a ZSTD payload. For larger trusted
local inputs, the Python API accepts explicit `ArchiveLimits`. Setting
`file_bytes=None` disables the separate per-file cap. The finite
`total_output_bytes` budget still bounds each file and the full archive output.
Names must be safe Windows components and unique ignoring case. Extraction
requires the expected archive SHA-256 and a new non-link destination.

The original 1 KiB sample was compared byte-for-byte with a local unpacked
reference: 56 files (28 raw PNGs and 28 compressed files, including six mixed
frame/literal PNGs) matched, totalling 9,714,338 bytes.
The 256 KiB profile was observed in installed Relaunched Meshes.fpk and
Materials.fpk; raw empty files were observed in Workshop 3798642533.
Synthetic regression fixtures cover both profiles, multiple blocks, short
tails, mixed literals, malformed inputs, bounded output and empty files.
Real-sample validation is recorded separately; archive decoding is not mesh
triangle statistics or game compatibility certification. No copyrighted
game archives or extracted resources are included in this repository.
