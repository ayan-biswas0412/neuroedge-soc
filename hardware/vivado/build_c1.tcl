# Integration recipe: not tool-validated while the Vivado host is unavailable.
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
    if {[llength [get_ipdefs -all $old]]==0} {
        set name [lindex [split $old :] 2]
        set candidates [lsort -dictionary -decreasing [get_ipdefs -all xilinx.com:ip:${name}:*]]
        if {[llength $candidates]==0} {error "Missing required IP $name"}
        set source_text [string map [list $old [lindex $candidates 0]] $source_text]
    }
}
# Vendor script resolves its constraints relative to itself.
file mkdir [file join $work constraints]
file copy -force [file join $root hardware vivado urbana_minimal.xdc] [file join $work constraints bd-mem.xdc]
set migrated [file join $work UrbanaDDRtest-migrated.tcl]
set f [open $migrated w];puts $f $source_text;close $f
source $migrated
add_files -norecurse [file join $root hardware rtl sce_axi_lite.sv]
update_compile_order -fileset sources_1
current_bd_design bd
set_property CONFIG.C_USE_FPU 2 [get_bd_cells microblaze_0]
set_property CONFIG.NUM_MI 3 [get_bd_cells axi_smc]
create_bd_cell -type module -reference sce_axi_lite sce_0
connect_bd_intf_net [get_bd_intf_pins axi_smc/M02_AXI] [get_bd_intf_pins sce_0/S_AXI]
connect_bd_net [get_bd_pins clk_wiz_1/clk_out1] [get_bd_pins sce_0/aclk]
connect_bd_net [get_bd_pins rst_clk_wiz_1_100M/peripheral_aresetn] [get_bd_pins sce_0/aresetn]
set regs [get_bd_addr_segs -of_objects [get_bd_intf_pins sce_0/S_AXI]]
if {[llength $regs]!=1} {error "Expected one inferred SCE register segment; inspect module interface metadata"}
create_bd_addr_seg -range 0x00010000 -offset 0x44a00000 [get_bd_addr_spaces microblaze_0/Data] [lindex $regs 0] SEG_sce_registers
validate_bd_design
save_bd_design
set bdfile [get_property FILE_NAME [current_bd_design]]
generate_target all [get_files $bdfile]
set wrapper [make_wrapper -files [get_files $bdfile] -top]
add_files -norecurse $wrapper
set_property top bd_wrapper [current_fileset]
launch_runs synth_1 -jobs 4
wait_on_run synth_1
if {[get_property PROGRESS [get_runs synth_1]] ne "100%"} {error "Synthesis did not complete"}
launch_runs impl_1 -to_step route_design -jobs 4
wait_on_run impl_1
if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} {error "Implementation did not complete"}
open_run impl_1
report_timing_summary -file [file join $work timing.rpt]
report_utilization -file [file join $work utilization.rpt]
report_drc -file [file join $work drc.rpt]
set paths [get_timing_paths -delay_type max -max_paths 1]
if {[llength $paths]==0 || [get_property SLACK [lindex $paths 0]]<0} {error "Timing closure failed; no bitstream exported"}
set hold_paths [get_timing_paths -delay_type min -max_paths 1]
if {[llength $hold_paths]==0 || [get_property SLACK [lindex $hold_paths 0]]<0} {error "Hold timing failed; no bitstream exported"}
write_bitstream -force [file join $work neuroedge.bit]
write_hw_platform -fixed -include_bit -force -file [file join $work neuroedge.xsa]
