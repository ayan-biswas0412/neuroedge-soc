# NeuroEdge SoC intermediate engineering report

**Intermediate C1 pre-hardware acceptance: PASS.**

Date: 14 November 2026. This report uses the working **C1 pre-hardware milestone**
defined in [the acceptance checklist](../../docs/intermediate-milestone.md).
The user confirmed that there is no course-specific intermediate rubric. Physical
FPGA execution is assigned to the user's lab session under the earlier handoff.

## System built

The system consumes 18 EEG channels at 256 Hz and produces a seizure score and
3-of-5 alarm once per one-second decision hop after context warm-up. The trained
model contains 17,814 parameters. C0 executes the complete detector in software.
C1 replaces the three convolution sum stages with a 16-lane AXI-Lite peripheral.
MicroBlaze retains filtering, spectral features, scaling and neural-network
post-processing. Both configurations share the same runtime and alarm code.

```mermaid
flowchart LR
    A[18-channel EEG replay in DDR] --> B[MicroBlaze causal filters]
    B --> C[Hann DFT, power and log2]
    C --> D[32-frame context and quantization]
    D --> E[INT16 convolution patches]
    E --> F[C0 software sums]
    E --> G[C1 AXI-Lite SCE]
    F --> H[Bias, ReLU, SE and pooling]
    G --> H
    H --> I[Final FC, score and alarm]
```

Each SCE lane multiplies signed INT16 operands and accumulates into signed INT48.
The interface accepts independent AXI address/data arrivals and returns explicit
status, error and timeout handling. Independent synchronous memory banks infer
17 RAMB18 blocks. Software reuses weights across pixels and loads each input
patch through programmed I/O. Intermediate real-valued front-end and post-processing
operations use float32. The [engineering guide](../../docs/engineer-onboarding.md)
provides the detailed source and interface map.

## Fresh verification campaign

The final host campaign tested committed source `6dbf1ee` in a new snapshot and
completed in 94.945 seconds on the development Mac. The fresh vendor build used
merged baseline `4e31253`. The intervening commit added the acceptance runner and
documentation. Firmware, RTL and hardware build sources are identical across
these revisions. Input hashes and exact commands are retained in the evidence.

| Check | Observed result |
|---|---|
| Python arithmetic/signal-processing blocks | PASS, 34 tests |
| Trained-model tests | PASS, 5 tests |
| AXI RTL, host driver and C runtime regression | PASS, including 61 bit-exact MAC commands and 25 trained-model cases |
| C shared runtime | Compiled from source with strict warnings and floating-point contraction disabled |
| CNN validation | PASS on 3,590 real-EEG windows |
| Continuous C replay | PASS on 921,600 samples/channel, yielding 3,596 decisions and 3,590 scored decisions |
| Alarm reconstruction | PASS against the threshold and smoothing reference |
| End-to-end notebook | Executed successfully with raw EDF available |
| Campaign failure handling | Missing-input failure report and preservation of an existing evidence directory checked |

The earlier campaign also passed. After adding explicit prerequisite and evidence
preservation checks to the runner, the final campaign reran from a committed
revision. The evidence under [host](host/) records that final run.

## Numerical and detector results

| Validation comparison | Result |
|---|---|
| Float AUROC | 0.9968309859 |
| Full C0 AUROC | 0.9968309859 |
| AUROC drop | 0.0 |
| Maximum full-pipeline score difference | 0.0003117919 |
| Maximum CNN-only score difference | 0.0000898151 |
| Saved trace maximum logit difference | 0.0000292063 |

The validation recording is chb01_15. The frozen model was trained on chb01_03 and
chb01_04, with chb01_26 held out. The earlier held-out baseline detected its single
seizure event and produced 66 false-alarm onsets. This campaign preserves the
weights and threshold. These results establish implementation agreement for the
chosen model. Improving false-alarm behavior remains model-development work.

The full proposal's V1 criterion requires bit-exact comparisons at every
intermediate. Current continuous validation compares outputs and alarms with a
float reference, while the RTL gate checks exact integer MAC sums. The report
therefore retains V1 as partial under the broader proposal verification ladder.

## Fresh FPGA build

The combined build recipe completed from a fresh source tree with exit code 0,
including the automatic post-route closure step, bitstream/XSA export and both
firmware builds. This closes the prior report's clean-build reproducibility gap.
See the [vendor verification summary](vendor/verification.json),
[Vivado log](vendor/fresh-vivado.log) and [Vitis log](vendor/fresh-vitis.log).

| Fresh build check | Observed result |
|---|---|
| Routed LUTs / registers / BRAM tiles / DSPs | 15,444 / 16,681 / 27.5 / 22 |
| Setup / hold / pulse-width slack | +0.013 / +0.023 / +0.187 ns |
| Timing failing endpoints | 0 |
| DRC | 0 errors, 32 DSP pipeline warnings and one vendor MIG buffer warning |
| Bitstream and XSA | PASS, embedded and delivered bitstream bytes match |
| Clock/cache/address contract | PASS |
| EEG replay and DDR-test ELF load bounds | PASS |
| Lab archive | All 15 files checked against the manifest |

The target is the assumed Urbana V2I1,
XC7S50-CSGA324-1, with 128 MiB DDR and a 100 MHz MicroBlaze/SCE domain.

The generated clock wizard and block-design constraints declare a 10 ns input
clock. The board XDC also declares a 10 ns clock, named `board_100mhz`. Vivado
reports a clock override warning for this duplicate declaration. The declared
periods agree. Retain this warning alongside the actual timing summary when
reviewing a future constraint change.

## Reproduction and lab continuation

Run the [intermediate acceptance workflow](../../docs/intermediate-milestone.md).
The host campaign creates a fresh source snapshot, compiles its runtime, reads
local raw data and feature cache, and saves logs without modifying the checkout's
previous generated evidence. Use a new output directory for each run.

The vendor build starts from a fresh extracted source tree and fresh Vivado and
Vitis workspaces. Its vendor DDR input has SHA-256
`ea1e1ac359cfb82bc1d17f1e6c00b26c16204b0716886fcb5e720f2dbd3c8dc8`.
The lab runbook and packaged replay preserve the same frozen detector inputs.

The next physical checks are board identity, DDR calibration/memory test, complete
C0/C1 logit and alarm equality, and 200 timed decisions after 50 warm-up decisions.
Use the supplied CSV analyzer for median/p95 and component breakdown. Physical
latency, speedup and energy await those measurements. DMA, C2/C3 and final INT8
inference are later implementation gates. The 414,720 simulated MAC cycles per
decision cover accelerator compute only.
