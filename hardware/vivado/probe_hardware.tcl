# Read-only JTAG inventory. Does not program or reset a device.
open_hw_manager
if {[catch {connect_hw_server -url localhost:3121} message]} {
    puts "HW_SERVER_UNAVAILABLE: $message"
    close_hw_manager
    exit 2
}
set targets [get_hw_targets -quiet]
puts "JTAG_TARGET_COUNT: [llength $targets]"
foreach target $targets {
    puts "JTAG_TARGET: $target"
    current_hw_target $target
    if {[catch {open_hw_target} message]} {puts "TARGET_OPEN_FAILED: $message";continue}
    foreach device [get_hw_devices -quiet] {puts "JTAG_DEVICE: $device PART=[get_property PART $device]"}
    close_hw_target
}
disconnect_hw_server
close_hw_manager
