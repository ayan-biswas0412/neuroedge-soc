# From repository root, generate vectors with `make vectors LANES=16` first.
# Set FPGA_PART to the exact part from your installed Urbana board definition.
if {![info exists ::env(FPGA_PART)]} {
    error "Set FPGA_PART to the board's exact FPGA part/package/speed grade"
}
set lanes 16
if {[info exists ::env(SCE_LANES)]} { set lanes $::env(SCE_LANES) }
if {$lanes ni {4 8 16 32}} { error "SCE_LANES must be 4, 8, 16 or 32" }
set root [file normalize [file join [file dirname [info script]] ..]]
set vectors [file join $root build p$lanes vectors.txt]
if {![file exists $vectors]} { error "Run make vectors LANES=$lanes first" }
open_project [file join $root build hls_p$lanes]
set_top sce_dot
add_files [file join $root hardware sce_dot.cpp] -cflags "-std=c++14 -DSCE_LANES=$lanes"
add_files -tb [file join $root hardware test_sce.cpp] -cflags "-std=c++14 -DSCE_LANES=$lanes"
add_files -tb $vectors
open_solution solution1 -flow_target vivado
set_part $::env(FPGA_PART)
create_clock -period 10 -name default
csim_design
# Synthesis is opt-in; this tile is not yet the complete AXI SCE peripheral.
if {[info exists ::env(RUN_SYNTH)] && $::env(RUN_SYNTH) eq "1"} { csynth_design }
exit
