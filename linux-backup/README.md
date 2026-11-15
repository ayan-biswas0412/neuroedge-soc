# NeuroEdge Linux workspace backups

This folder preserves project files that ordinary source commits exclude,
including generated Vivado/Vitis workspaces and hardware handoff artifacts.
It is a project backup, not a backup of the Linux account or machine.

## 2026-11-14 snapshot

Source: `ececomp4.ecn.purdue.edu`

Directory: `/home/ecegrid/a/695r26/neuroedge-intermediate-20261114`

The snapshot contains the complete directory as archived after the timing
repair in [PR #15](https://github.com/ayan-biswas0412/neuroedge-soc/pull/15):

- Python, RTL, C firmware, Tcl build scripts, notebooks and documentation.
- Vivado `.xpr`, generated IP and run files, routed checkpoints, bitstream/XSA.
- Vitis workspace, BSP/platform files and compiled firmware.
- Available replay/model artifacts, reports and logs.
- The retained pre-repair run (`timing-before-run-fix`) for comparison.

The current implementation passes setup +0.013 ns, hold +0.023 ns and
pulse width +0.187 ns. The pre-repair backup intentionally contains the old
failing run. This is a one-time snapshot; subsequent Linux changes are not
automatically synchronized. It does not include other project directories,
the home directory, tool installations, licenses, or files outside this tree.

The gzip archive is split into 45 MiB parts to keep every Git object below
GitHub's per-file limit. These are ordinary committed files, not LFS pointers.
`2026-11-14/manifest.json` records the original path, complete file inventory,
per-file hashes, archive hash and part hashes.

## Restore on Linux

Clone this repository (or download this folder), then run:

```sh
cd linux-backup/2026-11-14
sha256sum -c SHA256SUMS
cat neuroedge-linux.tar.gz.part* > /tmp/neuroedge-linux-restored.tar.gz
printf '%s  %s\n' \
  14db01dd2437d84e4b3e0725e3507bd511b78615153143421478938c6fb6288f \
  /tmp/neuroedge-linux-restored.tar.gz | sha256sum -c -
# Use a new, empty directory; do not overwrite an active project.
mkdir -p "$HOME/neuroedge-restored-20261114"
tar -xzf /tmp/neuroedge-linux-restored.tar.gz -C "$HOME/neuroedge-restored-20261114"
```

On macOS, substitute `shasum -a 256 -c` for `sha256sum -c`.
Allow approximately 1 GB free space for the archive and extracted workspace.

Vivado/Vitis **2023.2** must be installed separately. Generated tool workspaces
can retain absolute paths to the original Linux location. This archive is not
a promise of relocation without repair: inspect paths when opening the `.xpr`
or Vitis workspace elsewhere. For a portable rebuild, use the restored source
and `hardware/vivado/build_c1.tcl` in a fresh working copy, followed by
`hardware/vitis/build_firmware.tcl`; consult `docs/fpga-lab-handoff.md`.
The final `.dcp`, `.bit`, `.xsa` and ELF files are also preserved for inspection
and the matching lab workflow. Physical board testing is still pending.

See `2026-11-14/verification.md` for backup-integrity checks.
