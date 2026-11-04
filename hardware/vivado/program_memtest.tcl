# Volatile lab-only programming; run before program_replay.tcl.
if {$argc!=1} {error "Supply the compiled DDR memory-test ELF"}
set root [file normalize [file join [file dirname [info script]] ../..]]
set elf [file normalize [lindex $argv 0]]
set bit [file join $root build fpga-c1 vivado neuroedge.bit]
foreach path [list $elf $bit] {if {![file exists $path]} {error "Missing $path"}}
connect
targets -set -filter {name =~ "xc7s50*"}
fpga -file $bit
after 3000
targets -set -filter {name =~ "MicroBlaze*"}
rst -processor
dow $elf
con
