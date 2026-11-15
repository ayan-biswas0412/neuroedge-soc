# Runs inside impl_1 before Vivado saves its routed checkpoint.
set worst [get_timing_paths -delay_type max -max_paths 1]
if {[llength $worst] && [get_property SLACK [lindex $worst 0]] < 0} {
    phys_opt_design -directive AggressiveExplore
    route_design -directive Explore
}
# Vivado generates its default reports before the POST hook. Refresh them
# after optimization so the Reports tab describes the checkpoint saved next.
create_report "impl_1_route_report_drc_0" "report_drc -file bd_wrapper_drc_routed.rpt -pb bd_wrapper_drc_routed.pb -rpx bd_wrapper_drc_routed.rpx"
create_report "impl_1_route_report_methodology_0" "report_methodology -file bd_wrapper_methodology_drc_routed.rpt -pb bd_wrapper_methodology_drc_routed.pb -rpx bd_wrapper_methodology_drc_routed.rpx"
create_report "impl_1_route_report_power_0" "report_power -file bd_wrapper_power_routed.rpt -pb bd_wrapper_power_summary_routed.pb -rpx bd_wrapper_power_routed.rpx"
create_report "impl_1_route_report_route_status_0" "report_route_status -file bd_wrapper_route_status.rpt -pb bd_wrapper_route_status.pb"
create_report "impl_1_route_report_timing_summary_0" "report_timing_summary -max_paths 10 -report_unconstrained -file bd_wrapper_timing_summary_routed.rpt -pb bd_wrapper_timing_summary_routed.pb -rpx bd_wrapper_timing_summary_routed.rpx -warn_on_violation"
create_report "impl_1_route_report_incremental_reuse_0" "report_incremental_reuse -file bd_wrapper_incremental_reuse_routed.rpt"
create_report "impl_1_route_report_clock_utilization_0" "report_clock_utilization -file bd_wrapper_clock_utilization_routed.rpt"
create_report "impl_1_route_report_bus_skew_0" "report_bus_skew -warn_on_violation -file bd_wrapper_bus_skew_routed.rpt -pb bd_wrapper_bus_skew_routed.pb -rpx bd_wrapper_bus_skew_routed.rpx"
