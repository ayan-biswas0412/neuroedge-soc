# NeuroEdge SoC — local FPGA web console

Sarthak Antal and Ayan Biswas · ECE 695SOC · Research prototype

## Quick start on your Mac or Linux workstation

This dashboard uses the existing OpenSSH client and Python 3 (3.8+). No Flask, Node, `tio`, `picocom`, or package installation is required for the raw BIN / built-in-record workflow. The remote demo's existing Python dependencies and vendor tools must already work. EDF input additionally needs local `numpy` and `pyedflib`. The browser is local, not a hosted service. No secrets should be entered into this application or uploaded to ChatGPT.

1. Extract `neuroedge_web_v2` and open Terminal on your Mac in that directory.
2. Copy `config.example.json` to `config.json`. Replace `YOUR_PURDUE_USERNAME`
   with your actual Linux account and adjust the Linux paths, hosts, and UART if
   needed. For this project, the demo location must point to the verified
   four-record deployment. Run the one-time SSH setup (existing key defaults to
   `~/.ssh/id_ed25519`):
   ```sh
   bash setup_mac.sh
   ```
   This creates `config.json` only if missing, uses the same identity for both SSH hops, and checks the host keys interactively. Verify the offered fingerprints independently (Purdue ECN or a trusted workstation console) before accepting. An unknown host key is not a private-key authentication error. Changed host keys are not automatically removed. If a different key was used by Codex, edit `identity_file` in `config.json` to its existing local path, not its contents or `.pub` file. For encrypted keys, use `ssh-add ~/.ssh/id_ed25519` (or the actual key path) to unlock the key in your Mac's SSH agent. Never copy a private key into this project.
3. Start the dashboard (first checks the exact noninteractive connection):
   ```sh
   bash start_mac.sh
   ```
   Both SSH hops use explicit `IdentityFile` selection, `IdentitiesOnly=yes`, `BatchMode=yes` and `StrictHostKeyChecking=yes` during normal operation. The setup command temporarily uses interactive `ask` mode; it does not disable host-key verification. No agent forwarding, no private-key contents in browser or remote request. The local Python server uses your Mac's OpenSSH installation and known_hosts. To start the interface without preflight, use `python3 app.py --config config.json` after creating the config.
4. Open **http://127.0.0.1:8765** in your browser. Click **Check remote environment**. The check reads the actual lab-host files and UART permissions without programming the FPGA. It cannot confirm JTAG exclusivity. The run will invoke the existing runner's JTAG selection/programming checks. Close all Vitis/XSDB and serial applications before running; confirm that the board is yours to use. The per-account lock protects only dashboard runs, not other lab users or unrelated applications.
5. Select `chb01_26` (held-out), confirm exclusive board access, and click **Program board & run**. This runs all four modes sequentially using the same approved final C3 bitstream and ELF. The original runner captures UART; the dashboard tails its logs over SSH. Raw logs, JSON, reports and metadata are collected under `runs/<job-id>/` locally. The remote runner also keeps its original run output. Download evidence from the page.

On the lab workstation itself, use `"local_mode": true` in config.json and start the app there, opening the browser on the same computer. Do not bind the server to a public interface. No public multi-user auth or TLS is implemented. If your Mac cannot SSH to the lab, local mode can still work on the lab machine.

### EEG uploads

* Built-in records are the four approved 32-second CHB-MIT clips. The latest context export records 28 decisions/mode. Training/validation/test labels are preserved.
* BIN: exactly 294,912 bytes = 8,192 time samples × 18 channels × 2 bytes. Time-major little-endian signed INT16, trained montage order, 256 Hz, 0.25 µV/count. Start time is the original recording offset, not a crop command for BIN.
* EDF: optional `python3 -m pip install numpy pyedflib` **on the dashboard machine only**. Choose an EDF up to 64 MiB, enter a JSON array of 18 channel labels or zero-based EDF indices in the trained model order, and choose the 32-second start offset. The converter rejects non-256-Hz channels, other physical units, missing labels, ambiguous labels without explicit indices, repeated channel selections, or insufficient samples. It converts µV × 4, rounds half away from zero, saturates INT16, and interleaves time-major. Compare with the project's canonical `neuroedge/eeg_demo.py` mapping before using custom files. Use the canonical `MONTAGE` list in the repository’s `neuroedge/eeg_demo.py`. For CHB-MIT files with a duplicate `T8-P8` label, use the index of the first occurrence to match the training loader. Optional offline helper: `python3 convert_edf.py recording.edf --list-channels` then `python3 convert_edf.py recording.edf --channels channels.json --start 1848 --output clip.bin`.
* Enter seizure annotation intervals as original-recording seconds, e.g. `[[1862,1963]]`. Blank means unknown truth (no accuracy); `[]` explicitly means no annotated seizures. The score/alarms are still shown. This is not a medical diagnosis.
* Custom files are sent through SSH as the validated 32-second binary only. The remote agent copies the approved demo and records into a new private staging directory and replaces a **staged** selector slot (`chb01_26`); the original recordings and firmware are never modified. UI metadata says `custom`, not held-out. The staged replay keeps the exact required sample count, mode list and selector ID. The runner checks the staged input checksum and reports that run as custom. Built-in replay uses the original CLI unchanged. Staging directories are retained for reproducibility; remove them manually when no longer needed.

## Measurement semantics

The newest supplied handoff supersedes the older C1 project and UART pin issue. The short-demo runner is `/home/ecegrid/a/695r26/neuroedge-four-record-demo/demo/run.py`; final routed C3 project is `/home/ecegrid/a/695r26/neuroedge-c3-bram/build/fpga-c1/vivado`. Hashes in config are the approved final bitstream/ELF from the handoff. An artifact mismatch blocks programming; review and deliberately update config only for a verified new build. The exact Git commit of the deployed files is unknown unless a Git checkout is detected (and a checkout HEAD alone does not prove artifact provenance).

* Historical startup view: aggregate board measurements copied from the provided export, not newly collected data; p95 and score traces are blank until a real run.
* UART parser accepts original board schema, checks ordered indices, source, arithmetic accounting, matching flags, score rows, clock consistency and pass markers. It converts each row with `1000 * cycles / clock_hz`. Median and interpolated p95 use indices 1–27; first decision excluded. During execution partial metrics are diagnostic. No accepted speedup until all four modes complete successfully. C1 firmware match means logits + alarms; C2/C3 means alarms only.
* Breakdown: transfer, accelerator, readback and residual other. C3 busy includes power/log, not just MAC. Independent filter/DFT/postprocessing/poll/DMA timers do not exist yet.
* Annotation labels use ≥0.5 s overlap with the newest one-second interval ending at the decision time. Confusion uses all 28 decisions and smoothed alarm. No full-record quality claim from clips.
* The same C3 fabric is programmed for C0–C3. Vivado utilization/timing/DRC reports are attached with their hashes and paths; the matching bitstream hash is checked. Reports need inspection for final-run provenance; they are not independent per-mode resource estimates. ELF sections are read using `mb-size -A`; if missing, unavailable is shown.
* DDR PASS is only reported when a fresh DDR marker is present in UART, not inferred from previous experiments. The short runner may not perform a separate DDR test. Do not launch the old C1 bitstream/ELF to benchmark C3.
* Not yet measured: 50+200 formal protocol (requires matched new C0–C3 ELF), full-record held-out scoring, 30-minute sustained replay, isolated CPU stage times, DDR/data movement/bandwidth counters, peak stack/heap, power/energy, per-mode routed area. These must be new firmware or measurement campaigns; do not use historical or analytical values as live measurements. The parser includes a formal-row validation branch but the UI deliberately does not launch a non-existent firmware. DMA is not implemented in the deployed design.

## Verification and limitations

Run `python3 -m unittest discover -s tests -v`. All fixture data are synthetic test fixtures, not board measurements. See verification.txt for the test scope of this checked-in version. Test the built-in record first, then custom BIN, then EDF. If SSH fails, run the exact jump-host command above; if UART busy, close `tio`/Vitis and retry. If the runner produces a different log or metadata schema, preserve the logs and update the adapter rather than weakening acceptance checks.

The local web process should stay running during an active run; do not close it abruptly. The remote runner has a configured timeout, and the agent terminates its process group on timeout. The dashboard does not provide a board-reset button or flash programming; the original runner uses volatile programming. After any unexpected disconnect, check the lab process list and board ownership before retrying.

## v2 SSH verification

Nine local tests pass, including three additional SSH configuration/error tests. This environment has no OpenSSH client and cannot access the Mac key, Purdue SSH, or FPGA. Actual host fingerprints, passphrase/agent setup and live connection must be verified on the Mac. No firmware, remote runner or board measurements were changed in this revision.
