# Rerun routing and its closure hook using the existing placed design.
set root [file normalize [file join [file dirname [info script]] ../..]]
set work [file join $root build fpga-c1 vivado]
open_project [file join $work neuroedge.xpr]
add_files -fileset utils_1 -norecurse [file join $root hardware vivado close_timing.tcl]
set_property STEPS.ROUTE_DESIGN.TCL.POST [file join $root hardware vivado close_timing.tcl] [get_runs impl_1]
reset_run impl_1 -from_step route_design
launch_runs impl_1 -to_step route_design -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} {error "Implementation did not complete"}
open_run impl_1
source [file join $root hardware vivado finish_c1.tcl]
