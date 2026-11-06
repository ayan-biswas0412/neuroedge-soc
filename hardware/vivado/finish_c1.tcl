# Shared by a fresh build and timing-closure retries on the same routed design.
# Post-route physical optimization repairs small routing-dominated violations.
set worst [get_timing_paths -delay_type max -max_paths 1]
if {[llength $worst] && [get_property SLACK [lindex $worst 0]] < 0} {
    phys_opt_design -directive AggressiveExplore
    route_design -directive Explore
}
report_timing_summary -file [file join $work timing.rpt]
report_utilization -file [file join $work utilization.rpt]
report_drc -file [file join $work drc.rpt]
set paths [get_timing_paths -delay_type max -max_paths 1]
if {[llength $paths]==0 || [get_property SLACK [lindex $paths 0]]<0} {error "Timing closure failed; no bitstream exported"}
set hold_paths [get_timing_paths -delay_type min -max_paths 1]
if {[llength $hold_paths]==0 || [get_property SLACK [lindex $hold_paths 0]]<0} {error "Hold timing failed; no bitstream exported"}
write_checkpoint -force [file join $work neuroedge_final.dcp]
# Hardware export discovers the bitstream in the implementation run directory.
set run_bit [file join [get_property DIRECTORY [get_runs impl_1]] bd_wrapper.bit]
write_bitstream -force $run_bit
file copy -force $run_bit [file join $work neuroedge.bit]
write_hw_platform -fixed -include_bit -force -file [file join $work neuroedge.xsa]
