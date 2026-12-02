# C3 resident spectral verification

Verified December 2, 2026 over USB UART on the Purdue Urbana XC7S50 board.
C3 reuses the 16-lane MAC for DFT and CNN operations and adds resident
DFT coefficient banks, sample reuse across three groups, and FPGA power
and Q12 log2. See hardware/demo/C3.md for the register and arithmetic contract.

## Live demo

The short held-out EEG excerpt contains 28 scored decisions per mode.
All modes produced 15 TP, 11 TN, 0 FP, 2 FN, and 26/28 (92.86%) alarm accuracy.
Both new spectral modes matched all 28 C0 alarm decisions. C0/C1 remain
bit-exact for logits and alarms. C2/C3 compare smoothed alarms and may have
different quantized scores than C0.

| Mode | Median decision (ms) | Median transfer (ms) | Median readback (ms) | Busy cycles |
|---|---:|---:|---:|---:|
| C0 | 1217.95 | 0 | 0 | 0 |
| C1 | 760.36 | 125.63 | 22.09 | 209856 |
| C2 | 676.51 | 187.07 | 29.74 | 266016 |
| C3 | 540.76 | 137.83 | 24.82 | 297120 |

All 27 steady decisions per mode matched the expected busy-cycle count.
C3 measured 2.25x speedup versus C0 and 1.25x versus C2. Timing medians
exclude the first decision, including initial resident coefficient loading.
The 200-window benchmark was not part of this short demo.

Independent native C emulation matched every board alarm in the clip, and
all compared scores agreed within 0.000001 including UART rounding.
On 3,590 validation decisions from chb01_15, C3 matched all C0 alarms
and its AUROC was 0.996838 versus 0.996831. The C2 host regression passed.
Simulation passed 96 resident spectral output comparisons and 85 existing
MAC cases with randomized AXI stalls and reset coverage.

## Hardware implementation

Separate read registers enabled block-RAM inference. The first C3 SCE
synthesis used 5,758 LUTs and 9 BRAM tiles. The final core used 2,244 LUTs,
17 BRAM tiles and 18 DSPs. The final full routed SoC used 16,668 LUTs,
17,695 registers, 36 BRAM tiles and 24 DSPs. Saved timing at 100 MHz:
setup +0.194 ns, hold +0.019 ns, pulse width +0.187 ns, zero failing endpoints.
The XSA embeds the delivered bitstream, and its hardware handoff matched
the existing firmware platform after removing timestamp metadata.

Artifacts:
- Bitstream SHA-256 `6d019641c69bd250e722afbc9862d5a1c1748db3fe0f88bac614bc4d6c14c5f6`
- ELF SHA-256 `8cc7724f1642b080381f02a3e4e152d7e7025739c65b40317eb87b5db95b19a4`
- Replay SHA-256 `11530265544ad15c0da83bab0350679b9dbd633c28c4f020e7e18a38ac49aaa7`

Run on ee217lnx11 from `/home/ecegrid/a/695r26/neuroedge-c3-bram/demo`:
`python3 run.py --uart /dev/ttyUSB1`.
