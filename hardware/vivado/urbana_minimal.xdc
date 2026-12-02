# Urbana V2I1: clock, pushbutton0 reset, USB UART, DDR calibration LED.
# Physical pins from Real Digital's published Urbana constraint file:
# https://www.realdigital.org/downloads/1f07b1146ec59e165634a5b6c782a17d.txt
# DDR pins/standards are emitted by the vendor MIG configuration, not duplicated here.
set_property -dict {PACKAGE_PIN N15 IOSTANDARD LVCMOS33} [get_ports clk_100mhz]
create_clock -period 10.000 -name board_100mhz [get_ports clk_100mhz]
set_property -dict {PACKAGE_PIN J2 IOSTANDARD LVCMOS25} [get_ports sys_rst]
# The schematic names are from the FT2232 perspective: B16 is bridge TX
# (FPGA RX) and A16 is bridge RX (FPGA TX). See schematic sheets 10 and 12.
set_property -dict {PACKAGE_PIN A16 IOSTANDARD LVCMOS33} [get_ports uart_txd]
set_property -dict {PACKAGE_PIN B16 IOSTANDARD LVCMOS33} [get_ports uart_rxd]
set_property -dict {PACKAGE_PIN C13 IOSTANDARD LVCMOS33} [get_ports init_calib_complete]
set_property CFGBVS VCCO [current_design]
set_property CONFIG_VOLTAGE 3.3 [current_design]
