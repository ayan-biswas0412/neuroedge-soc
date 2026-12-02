# Volatile board configuration. The UART reader must already be open.
if {$argc != 1} {error "Usage: launch.tcl <demo directory>"}
set dir [file normalize [lindex $argv 0]]
connect -url tcp:127.0.0.1:3121
set devices [targets -filter {name =~ "xc7s50*"}]
if {[llength [split [string trim $devices] "\n"]] != 1 ||
    ![regexp {^\s*([0-9]+)} $devices -> target]} {
    error "Expected exactly one XC7S50 JTAG target"
}
targets -set $target
fpga -file [file join $dir neuroedge.bit]
after 3000
targets -set -filter {name =~ "MicroBlaze #*"}
rst -processor
dow [file join $dir demo.elf]
dow -data [file join $dir demo-replay.bin] 0x81000000
con
puts "FPGA programmed; demo firmware started."
