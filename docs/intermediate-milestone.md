# Intermediate C1 milestone

The working intermediate-stage boundary is a reproducible C0/C1 pre-hardware
system, validated against real EEG and prepared for lab execution. The user confirmed that there is no separate rubric and authorized proceeding
with the project. Physical board testing is reserved for the lab under the earlier
handoff instruction.

## Acceptance checklist

| Gate | Required evidence |
|---|---|
| Python baseline | Block tests and trained-model tests pass in a fresh source snapshot |
| Host/RTL integration | Existing randomized AXI, driver and runtime regression passes |
| Real EEG | Fresh shared C runtime passes CNN comparison and continuous validation on at least 500 scored windows |
| Signal-chain walkthrough | End-to-end notebook executes with saved model and locally available EDF |
| Tool reproducibility | Fresh Vivado project completes synthesis, route, timing closure, bitstream and XSA export from the combined recipe |
| Firmware | Fresh Vitis workspace builds EEG replay and DDR test against the fresh XSA |
| Handoff integrity | Timing/DRC, XSA embedded bitstream, cache/address/clock contract, ELF memory bounds and archive hashes pass checks |
| Report | Commands, source revision, inputs, observed results and pending gates are recorded together |

These are acceptance gates for the C1 INT16/float partition. The proposal's full
integer V0, every-intermediate V1, DMA/C2/C3 campaign and physical V4 each require
additional evidence under the [project verification plan](verification-plan.md).

## Run the host campaign

Install the Python dependencies in `requirements-eeg-demo.txt`, Icarus Verilog
and a C11 compiler. Obtain CHB-MIT data and the feature cache using the existing
[EEG reproduction workflow](../notebooks/README.md). The campaign specifically
needs `data/chbmit/chb01/chb01_15.edf` and `build/eeg_demo/chb01_15.npz`.

```sh
build/venv/bin/python -m scripts.verify_intermediate --output build/intermediate
```

The runner tests committed HEAD in a fresh snapshot. Commit implementation changes
before running it. It reads the checkout's EDF data and feature cache, compiles a
fresh shared library, and writes generated reports inside the snapshot. Logs and
`campaign.json` are collected in the output directory. Use a new `--output` directory for each run. Existing evidence is preserved by
rejecting a nonempty output directory. Missing real-EEG inputs produce a failed
prerequisite report before compilation. Check every command's exit code and the
reported validation window count. The source archive hash and input hashes identify
the tested inputs.

## Run the vendor build

On a Linux workstation with Vivado/Vitis 2023.2, use a fresh checkout or extracted
source archive and run from its root. Fetch the pinned vendor reference using
`python3 -m scripts.fetch_urbana_reference`, then follow the Vivado and Vitis commands
in the [lab runbook](fpga-lab-handoff.md). The remote verification uses a dedicated
`neuroedge-intermediate-20261114` directory. It preserves the previous C1 build.

Collect fresh timing, utilization, DRC, SCE synthesis and console reports together
with the exported binaries. Run `scripts.report_fpga_build` against those collected
files and `scripts.package_fpga_lab` to assemble the verified inputs and outputs.
Keep a matching manifest when transferring the resulting archive to the lab.

## Lab continuation

The lab engineer confirms the actual Urbana target, runs the DDR test, loads the
held-out recording, checks full C0/C1 equality and captures the timing rows.
Physical speedup follows from this capture. The initial 100 MHz MAC cycle conversion
covers only the accelerator's compute interval. Use measured transfer and software
time when choosing the next partition or DMA version.
