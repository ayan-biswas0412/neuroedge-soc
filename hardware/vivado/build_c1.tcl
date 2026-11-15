# Urbana C1 integration recipe; see reports for tool validation status.
# First: python -m scripts.fetch_urbana_reference
# Then: vivado -mode batch -source hardware/vivado/build_c1.tcl
set root [file normalize [file join [file dirname [info script]] ../..]]
set work [file join $root build fpga-c1 vivado]
file mkdir $work
set vendor [file join $root build fpga-c1 vendor UrbanaDDRtest.tcl]
if {![file exists $vendor]} {error "Run scripts.fetch_urbana_reference first"}
create_project neuroedge $work -part xc7s50csga324-1 -force
set f [open $vendor r];set source_text [read $f];close $f
# Migrate the generated script's version guard and IP references to the installed catalog.
regsub {set scripts_vivado_version [0-9.]+} $source_text "set scripts_vivado_version [version -short]" source_text
foreach old [lsort -unique [regexp -all -inline {xilinx.com:ip:[A-Za-z0-9_]+:[0-9.]+} $source_text]] {
    # -all includes obsolete IP definitions that cannot be instantiated for
    # this part. Resolve against the current catalog even if the old VLNV exists.
        set name [lindex [split $old :] 2]
        set candidates [lsort -dictionary -decreasing [get_ipdefs xilinx.com:ip:${name}:*]]
        if {[llength $candidates]==0} {error "Missing required IP $name"}
        set source_text [string map [list $old [lindex $candidates 0]] $source_text]
}
# Vendor script resolves its constraints relative to itself.
file mkdir [file join $work constraints]
file copy -force [file join $root hardware vivado urbana_minimal.xdc] [file join $work constraints bd-mem.xdc]
set migrated [file join $work UrbanaDDRtest-migrated.tcl]
set f [open $migrated w];puts $f $source_text;close $f
source $migrated
add_files -norecurse [file join $root hardware rtl sce_axi_lite.sv]
add_files -norecurse [file join $root hardware rtl sce_bd_wrapper.v]
update_compile_order -fileset sources_1
current_bd_design bd
set_property -dict [list CONFIG.C_USE_FPU 2 \
    CONFIG.C_DCACHE_BASEADDR 0x80000000 CONFIG.C_DCACHE_HIGHADDR 0x87FFFFFF \
    CONFIG.C_ICACHE_BASEADDR 0x80000000 CONFIG.C_ICACHE_HIGHADDR 0x87FFFFFF] [get_bd_cells microblaze_0]
set_property CONFIG.NUM_MI 3 [get_bd_cells axi_smc]
create_bd_cell -type module -reference sce_bd_wrapper sce_0
connect_bd_intf_net [get_bd_intf_pins axi_smc/M02_AXI] [get_bd_intf_pins sce_0/S_AXI]
connect_bd_net [get_bd_pins clk_wiz_1/clk_out1] [get_bd_pins sce_0/aclk]
connect_bd_net [get_bd_pins rst_clk_wiz_1_100M/peripheral_aresetn] [get_bd_pins sce_0/aresetn]
set regs [get_bd_addr_segs -of_objects [get_bd_intf_pins sce_0/S_AXI]]
if {[llength $regs]!=1} {error "Expected one inferred SCE register segment; inspect module interface metadata"}
create_bd_addr_seg -range 0x00010000 -offset 0x44a00000 [get_bd_addr_spaces microblaze_0/Data] [lindex $regs 0] SEG_sce_registers
validate_bd_design
foreach cache {D I} {
    set cpu [get_bd_cells microblaze_0]
    if {[get_property CONFIG.C_${cache}CACHE_BASEADDR $cpu] != 0x80000000 ||
        [get_property CONFIG.C_${cache}CACHE_HIGHADDR $cpu] != 0x87FFFFFF} {
        error "${cache}-cache must cover DDR only; MMIO must remain uncached"
    }
}
save_bd_design
set bdfile [get_property FILE_NAME [current_bd_design]]
generate_target all [get_files $bdfile]
set wrapper [make_wrapper -files [get_files $bdfile] -top]
add_files -norecurse $wrapper
set_property top bd_wrapper [current_fileset]
launch_runs synth_1 -jobs 4
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} {error "Synthesis did not complete"}
add_files -fileset utils_1 -norecurse [file join $root hardware vivado close_timing.tcl]
set_property STEPS.ROUTE_DESIGN.TCL.POST [file join $root hardware vivado close_timing.tcl] [get_runs impl_1]
launch_runs impl_1 -to_step route_design -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} {error "Implementation did not complete"}
open_run impl_1
source [file join $root hardware vivado finish_c1.tcl]
