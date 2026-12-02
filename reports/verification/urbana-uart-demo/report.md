# Urbana USB UART and NeuroEdge demonstration

Verified on `ee217lnx11.ecn.purdue.edu`, December 2, 2026, with an XC7S50
board and Vivado/Vitis 2023.2. The deployed design was the first pipelined C1
implementation (`c34daf1` SCE RTL) rebuilt in a separate Linux project with the
corrected pin constraints. This PR changes the pin mapping and adds the demo
tooling independently of the pipelined RTL.

## UART diagnosis and verification

The old FPGA TX assignment drove the net named TX from the FT2232 bridge's
perspective. Urbana schematic sheets 10 and 12 map BDBUS0 to B16 and BDBUS1 to
A16. FPGA RX uses B16 and FPGA TX uses A16. A temporary FPGA loopback echoed
the exact test string at 115200 baud through the USB serial port. The corrected
SoC then emitted the entire application trace through that same USB UART.
See the [manufacturer schematic](https://www.realdigital.org/downloads/064514e67fbab05a00650ce69af02486.pdf#page=10).

## Live result

Both modes passed all 28 decisions with bit-exact logits and alarms. The raw
UART capture includes the score, alarm and cycle counter rows. The clip is
prerecorded CHB-MIT `chb01_26`, 30:48 to 31:20, 18 channels at 256 Hz.
Data attribution: J. Guttag, CHB-MIT Scalp EEG Database, PhysioNet,
[doi:10.13026/C2K01R](https://doi.org/10.13026/C2K01R).

| Check | Observed |
|---|---:|
| USB UART | 115200 baud, 8-N-1 |
| First alarm in clip | recording 31:05.375, score 97.68% |
| C0 median per decision, excluding first | 1216.374 ms |
| C1 median per decision, excluding first | 759.188 ms |
| C1 MAC median | 2.099 ms |
| Median end-to-end demo speedup | 1.602x |
| Saved-route setup, hold, pulse slack | +0.153, +0.021, +0.187 ns |
| Failing timing endpoints | 0 |

The new XSA contains the delivered bitstream. The hardware handoff XML was
identical to the previous hardware platform after removing the build timestamp,
so the demo uses the existing Unified compiler settings and BSP. The demo ELF
fits the reserved firmware memory. This measures a short demo clip. The full
held-out recording and 200-window benchmark are separate tests.

```text
bitstream SHA-256  4d73ead0f1ae749064dec464bff7fe14b99f18be8611a4bb8493349add623290
demo ELF SHA-256   330dff693f7817c6343c8eb9ef247bd900795c34f3a672f333d8a5002ef9d7f7
clip SHA-256       11530265544ad15c0da83bab0350679b9dbd633c28c4f020e7e18a38ac49aaa7
```

On the lab machine run `python3 run.py --uart /dev/ttyUSB1` from
`/home/ecegrid/a/695r26/neuroedge-demo-uart/demo`.
