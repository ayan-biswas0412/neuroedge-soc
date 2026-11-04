# Run from XSCT 2023.2 with: xsct -eval "source hardware/vitis/build_firmware.tcl"
set root [file normalize [file join [file dirname [info script]] ../..]]
set xsa [file join $root build fpga-c1 vivado neuroedge.xsa]
if {[info exists ::env(NE_XSA)]} {set xsa [file normalize $::env(NE_XSA)]}
if {![file exists $xsa]} {error "Build and export the Vivado hardware first"}
set ws [file join $root build fpga-c1 vitis]
setws $ws
platform create -name neuroedge_platform -hw $xsa -proc microblaze_0 -os standalone
platform active neuroedge_platform
bsp config stdin axi_uartlite_0
bsp config stdout axi_uartlite_0
platform generate
app create -name eeg_replay -platform neuroedge_platform -template {Empty Application(C)}
set src [file join $ws eeg_replay src]
foreach name {board_main.c neuroedge_runtime.c neuroedge_runtime.h sce_driver.c sce_driver.h} {
    file copy -force [file join $root software fpga $name] $src
}
file copy -force [file join $root software fpga generated] $src
app config -name eeg_replay -set compiler-optimization {Optimize more (-O2)}
app config -name eeg_replay -add compiler-misc {-std=c11 -ffp-contract=off}
app config -name eeg_replay -add libraries m
# Preserve the BSP's architecture-specific vectors and startup sections, while
# reserving the upper DDR addresses for the raw EEG input loaded through JTAG.
set linker [file join $src lscript.ld]
set f [open $linker r];set ld [read $f];close $f
regsub {_STACK_SIZE : 0x[0-9A-Fa-f]+} $ld {_STACK_SIZE : 0x10000} ld
regsub {_HEAP_SIZE : 0x[0-9A-Fa-f]+} $ld {_HEAP_SIZE : 0x10000} ld
if {![regsub -nocase {(ORIGIN\s*=\s*0x80000000\s*,\s*LENGTH\s*=\s*)0x[0-9a-f]+} $ld {\10x01000000} ld]} {
    error "Expected DDR memory region missing from generated linker script"
}
set f [open $linker w];puts $f $ld;close $f
app build -name eeg_replay
puts "FIRMWARE_ELF: [file join $ws eeg_replay Debug eeg_replay.elf]"

# Build a separate destructive replay-region check; execute it before loading EEG.
app create -name ddr_memtest -platform neuroedge_platform -template {Empty Application(C)}
set memsrc [file join $ws ddr_memtest src]
file copy -force [file join $root software fpga board_memtest.c] $memsrc
file copy -force [file join $root software fpga generated] $memsrc
file copy -force $linker [file join $memsrc lscript.ld]
app config -name ddr_memtest -set compiler-optimization {Optimize more (-O2)}
app config -name ddr_memtest -add compiler-misc {-std=c11}
app build -name ddr_memtest
puts "MEMTEST_ELF: [file join $ws ddr_memtest Debug ddr_memtest.elf]"
