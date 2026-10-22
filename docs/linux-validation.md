# Linux validation - October 22, 2026

SSH target: `695r26@ececomp4.ecn.purdue.edu`, using the existing Mac Ed25519 key.
Remote project: `/home/ecegrid/a/695r26/neuroedge-soc-20261022`.
No private key material was copied to the server or repository.

## Environment and commands

- Vivado, Vitis and Vitis HLS: 2023.2 under `/package/eda/xilinx/`.
- Host compiler: `/usr/bin/g++` 8.5.0; Python: `/usr/bin/python3` 3.6.8.
- Explicit system compiler paths avoid unrelated Catapult tools earlier in PATH.

```sh
cd ~/neuroedge-soc-20261022
make test PYTHON=/usr/bin/python3 CXX=/usr/bin/g++
FPGA_PART=xc7s50csga324-1 SCE_LANES=16 RUN_SYNTH=1 \
  /package/eda/xilinx/Vitis_HLS/2023.2/bin/vitis_hls -f hardware/run_hls.tcl
```

## Observed results

- Six Python reference tests passed.
- Native Python/C++ vector comparisons: 512 at P=4, 506 at P=8, 503 at P=16,
  502 at P=32; all passed (2,023 total).
- Vitis HLS C-simulation: 503 P=16 vectors passed.
- HLS synthesis completed; Verilog and VHDL generated.
- HLS estimates: 16 DSP, 2,854 LUT, 952 FF, zero internal BRAM.
- Requested clock: 10 ns; estimated clock: 6.112 ns; uncertainty: 2.70 ns.
- Top-level latency remains unknown in the static report because taps is runtime-variable.

Zero BRAM does not mean the full engine needs no storage: samples and weight banks
are external memory interfaces in this prototype. Accumulation still uses portable
64-bit types. The full 48-bit datapath, controller, post-ops, AXI interfaces, memories
and MicroBlaze system remain pending. No RTL co-simulation, place-and-route or
board execution was performed. The HLS estimates do not establish achieved Fmax.

The [manufacturer page](https://realdigital.org/hardware/urbana) identifies the
XC7S50-CSGA324 device. Speed grade -1 is a preliminary synthesis assumption,
not verification of the physical board marking.

Reports: `reports/linux-20261022/sce_dot_csynth.rpt` and
`reports/linux-20261022/hls_p16_run.log`.
