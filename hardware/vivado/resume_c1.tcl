# Retry closure/export without repeating synthesis of an unchanged netlist.
set root [file normalize [file join [file dirname [info script]] ../..]]
set work [file join $root build fpga-c1 vivado]
open_project [file join $work neuroedge.xpr]
open_run impl_1
source [file join $root hardware vivado finish_c1.tcl]
