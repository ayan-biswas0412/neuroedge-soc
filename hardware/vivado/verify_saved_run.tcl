# Reopen the project in a separate process to check what the GUI will load.
set root [file normalize [file join [file dirname [info script]] ../..]]
set work [file join $root build fpga-c1 vivado]
open_project [file join $work neuroedge.xpr]
set report_failures [glob -nocomplain -directory [get_property DIRECTORY [get_runs impl_1]] .impl_1_route_report_*.fail]
if {[llength $report_failures]} {error "Native report generation failed: $report_failures"}
open_run impl_1
report_timing_summary -file [file join $work reopened_timing.rpt]
set setup [get_property SLACK [lindex [get_timing_paths -delay_type max -max_paths 1] 0]]
set hold [get_property SLACK [lindex [get_timing_paths -delay_type min -max_paths 1] 0]]
set run_setup [get_property STATS.WNS [get_runs impl_1]]
set run_hold [get_property STATS.WHS [get_runs impl_1]]
puts "REOPENED_SETUP_NS: $setup"
puts "REOPENED_HOLD_NS: $hold"
puts "RUN_SETUP_NS: $run_setup"
puts "RUN_HOLD_NS: $run_hold"
if {$setup < 0 || $hold < 0 || $run_setup eq "" || $run_hold eq "" ||
    $run_setup < 0 || $run_hold < 0} {error "Saved implementation run fails timing"}
puts "SAVED_RUN_TIMING_PASS"
