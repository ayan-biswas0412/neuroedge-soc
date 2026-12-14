# ECE 695R final submission

Ayan Biswas and Sarthak Antal implemented four EEG inference partitions on a RealDigital Urbana XC7S50. Start with the [final IEEE report](../report/output/NeuroEdge_SoC_Final_Report.pdf) and [presentation](presentation.pdf). The report includes the AI-use justification. Its [Overleaf project](../report/output/NeuroEdge_SoC_Overleaf.zip) builds with IEEEtran and TikZ.

## Run the live demo

1. Download the [four-record demo ZIP from the project release](https://github.com/ayan-biswas0412/neuroedge-soc/releases/tag/four-record-demo-v1). Extract it on the lab workstation. The bundle includes the recordings, attribution, approved bitstream, ELF and runner. Use Vivado/Vitis 2023.2 with the powered Urbana attached over JTAG and USB UART.
2. From the extracted directory run the following. Select the Xilinx serial device shown by the first command if its number differs.

   ~~~sh
   ls -l /dev/serial/by-id/
   cd demo
   python3 run.py --uart /dev/ttyUSB1 --record chb01_26
   ~~~

3. Watch the scores, alarms and four PASS markers. Review the per-mode latency and confusion counts at completion. The runner saves raw UART and debugger output under its runs directory. The other selections are chb01_03, chb01_04 and chb01_15.
4. For the browser version follow the [dashboard setup](../web/dashboard/README.md). Select the same record and click **Program board & run**. The CLI and dashboard use the same physical board, so run one at a time.

## Submission map

| Grading item | Source and verification |
|---|---|
| Software baseline and profiling | [MicroBlaze application, native reference and driver](../software/fpga), [C3 profiling and cycle breakdown](../reports/verification/c3-resident-spectral/report.md) |
| Accelerator | [Deployed RTL](../hardware/rtl), [registers, memory reuse and pipeline schedule](../hardware/demo/C3.md), [earlier HLS prototype](../hardware/sce_dot.cpp) and [HLS directives and flow](../hardware/run_hls.tcl) |
| System integration | [Vivado block-design build scripts and constraints](../hardware/vivado), [Vitis firmware build](../hardware/vitis/build_firmware.tcl), [demo-specific firmware preparation](../hardware/demo/prepare.py) |
| Implementation handoff | [Final XSA](vivado/neuroedge.xsa), [matching bitstream](vivado/neuroedge.bit), [tested ELF](vivado/demo.elf), [Vivado timing, utilization and power reports](vivado) |
| DSE and correctness | [Four-record UART results and metrics](../reports/verification/four-record-demo/report.md), [C2 verification](../reports/verification/c2-spectral), [C3 synthesis comparison and host regression](../reports/verification/c3-resident-spectral/report.md) |
| Website | [Dashboard source and setup](../web/dashboard), [dashboard verification](../web/dashboard/verification.txt) |

The deployed CPU is classic MicroBlaze. The accelerator uses AXI4-Lite programmed I/O and polling. C0–C3 compare partitions on one image. The single vendor power estimate applies to that image. Earlier C1 documentation and the Linux backup describe intermediate builds.

## Verify the archive

From this submission directory run `shasum -a 256 -c SHA256SUMS`. The XSA embeds the same bitstream delivered separately. The accompanying reports come from the C3 Vivado implementation run. From the repository root run `python3 -m scripts.verify_fpga_c1` for RTL verification with the documented simulator dependencies, or run `python3 -m unittest discover -s tests -v` inside web/dashboard for the dashboard fixtures.
