# Run with XSDB after building the Vitis ELF. Volatile FPGA programming only.
# xsdb hardware/vivado/program_replay.tcl path/to/neuroedge.elf
if {$argc!=1} {error "Supply the compiled Vitis ELF"}
set root [file normalize [file join [file dirname [info script]] ../..]]
set elf [file normalize [lindex $argv 0]]
set bit [file join $root build fpga-c1 vivado neuroedge.bit]
set data [file join $root build fpga-c1 replay.bin]
foreach path [list $elf $bit $data] {if {![file exists $path]} {error "Missing $path"}}
connect
targets -set -filter {name =~ "xc7s50*"}
fpga -file $bit
after 3000
targets -set -filter {name =~ "MicroBlaze*"}
rst -processor
# DDR must have completed calibration before download. Check the calibration LED.
dow $elf
dow -data $data 0x81000000
con
