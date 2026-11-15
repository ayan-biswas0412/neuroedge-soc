# Backup verification — 2026-11-14

PASS: archive downloaded from Purdue matches its remote SHA-256.

PASS: seven parts reassembled byte-for-byte into the original 294,534,894-byte
archive; each part checksum matches `SHA256SUMS` and `manifest.json`.

PASS: archive extracted into a temporary empty directory using Python's data
extraction filter. All 2,381 restored regular files match the manifest's SHA-256
hashes (2,969 total archive entries, including directories).

The project-only inventory found no symlinks or credential-like filenames
(`*.pem`, `id_*`, `.env*`, `*license*`). This is a filename check, not a
comprehensive content security audit. No account directories were included.

This verifies backup integrity and restoration, not a new implementation run.
Vivado timing verification is recorded inside the snapshot; generated workspace
relocation to a different machine/path was not tested. Tool installations are
not included. No new board test was performed.
