# Saved Vivado implementation timing correction

Status: **PASS**, verified 2026-11-14 with Vivado 2023.2 on
`695r26@ececomp4.ecn.purdue.edu`. Base: master `e6c3f21`.

## Failure and cause

The user's screenshot was correct for the old saved `impl_1`: WNS -0.110 ns,
TNS -0.189 ns, four setup endpoints failing; hold +0.023 ns and pulse width
+0.187 ns passed. The previous export script optimized the design after
`open_run`, producing a passing separate final checkpoint and bitstream without
updating the run checkpoint/native reports. The GUI therefore reopened the
pre-optimization implementation. This was a build-flow consistency defect.

## Correction

`build_c1.tcl` and `resume_c1.tcl` register `close_timing.tcl` as the route
post-hook. Physical optimization (`AggressiveExplore`) and rerouting (`Explore`)
now occur before Vivado writes the run's routed checkpoint. Vivado 2023.2 emits
native reports before the hook; the hook refreshes them after optimization,
including their PB/RPX data. `finish_c1.tcl` exports the saved implementation
without further optimization. Clock periods and timing exceptions are unchanged.

`verify_saved_run.tcl` opens the project in a separate process, rejects native
report failure markers, recomputes timing and checks saved run statistics.

## Verification

The existing placed design was rerouted using `resume_c1.tcl`; synthesis was
not repeated because RTL, constraints, IP and placement inputs were unchanged.
The previous project/run were retained under `timing-before-run-fix` remotely.

| Check | Result |
|---|---|
| Native routed report setup WNS / TNS | +0.013 / 0.000 ns |
| Native routed report hold WHS / THS | +0.023 / 0.000 ns |
| Pulse-width slack | +0.187 ns |
| Setup / hold / pulse-width failing endpoints | 0 / 0 / 0 |
| Separate-process reopened checkpoint | Setup +0.013, hold +0.023 ns |
| Saved dashboard stats | WNS +0.013489, WHS +0.022775 ns |
| Independent script | `SAVED_RUN_TIMING_PASS` |
| DRC | 0 errors; 32 DPIP-1 and 1 REQP-1709 warnings retained |
| Bitstream and XSA regeneration | PASS |
| XSA bitstream content / clock-cache-address contract | PASS |
| Handoff `bd.hwh` against intermediate build | Byte-identical |
| Existing firmware ELF memory bounds | PASS; firmware reused, not rebuilt |

Evidence: `native-timing.rpt`, `reopened_timing.rpt`, `timing.rpt`,
`drc.rpt`, `utilization.rpt`, `timing-run-fix.log`, `timing-reopen.log`,
and `verification.json` (artifact/source hashes). The artifact checker ran in
isolated local staging with newly downloaded bitstream/XSA and the previously
verified intermediate firmware/replay. SCE synthesis utilization is reused
from the unchanged intermediate synthesis. No arithmetic or firmware changes
were made, so numerical regression was not repeated for this build-flow fix.

## Viewing the repaired project

The repaired project is already at:

`/home/ecegrid/a/695r26/neuroedge-intermediate-20261114/build/fpga-c1/vivado/neuroedge.xpr`

Close the old GUI without saving its stale project state, reopen this project,
select **Open Implemented Design**, then **Reports → Timing → Report Timing
Summary**. Close old report tabs. The normal implementation run now passes;
opening a separate final checkpoint is no longer necessary.

To reproduce from the repository root:

```sh
vivado -mode batch -source hardware/vivado/resume_c1.tcl
vivado -mode batch -source hardware/vivado/verify_saved_run.tcl
```

For a clean build use `build_c1.tcl` instead of `resume_c1.tcl`; the hook is
registered by both. This verification exercised the resume path and the shared
hook/export path, not a second full synthesis.

The setup margin is only 13 ps at the reported precision. Future implementation
changes must rerun timing checks. Physical FPGA execution, measured latency,
and board power remain untested and assigned to the lab session. Historical
intermediate reports and lab archives remain snapshots of their original build.
