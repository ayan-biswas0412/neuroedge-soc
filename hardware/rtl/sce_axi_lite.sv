// C1 bring-up: reusable signed INT16 weights, INT48 sums, decoupled AXI4-Lite.
// Clock/reset are shared with the AXI master. No clock-domain crossing here.
module sce_axi_lite #(
    parameter integer LANES=16,
    parameter integer MAX_TAPS=288
)(
    (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK", X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF S_AXI, ASSOCIATED_RESET aresetn, FREQ_HZ 100000000" *)
    input wire aclk,
    (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST", X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
    input wire aresetn,
    (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI AWADDR", X_INTERFACE_PARAMETER = "PROTOCOL AXI4LITE, DATA_WIDTH 32, ADDR_WIDTH 16, READ_WRITE_MODE READ_WRITE" *)
    input wire [15:0] s_axi_awaddr, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI AWVALID" *)
    input wire s_axi_awvalid, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI AWREADY" *)
    output wire s_axi_awready,
    (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI WDATA" *)
    input wire [31:0] s_axi_wdata, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI WSTRB" *)
    input wire [3:0] s_axi_wstrb,
    (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI WVALID" *)
    input wire s_axi_wvalid, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI WREADY" *)
    output wire s_axi_wready,
    (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI BRESP" *)
    output reg [1:0] s_axi_bresp, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI BVALID" *)
    output reg s_axi_bvalid, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI BREADY" *)
    input wire s_axi_bready,
    (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI ARADDR" *)
    input wire [15:0] s_axi_araddr, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI ARVALID" *)
    input wire s_axi_arvalid, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI ARREADY" *)
    output wire s_axi_arready,
    (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI RDATA" *)
    output reg [31:0] s_axi_rdata, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI RRESP" *)
    output reg [1:0] s_axi_rresp,
    (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI RVALID" *)
    output reg s_axi_rvalid, (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_AXI RREADY" *)
    input wire s_axi_rready,
    output wire irq
);
    // The 64 KiB ABI reserves at most sixteen weight banks.
    initial begin
        if(LANES<1 || LANES>16 || MAX_TAPS<1 || MAX_TAPS>288)
            $error("Unsupported parameters for this ABI");
    end
    localparam IDLE=0, RUN=1, PICK=2, MAG=3, SCALE=4, NORM=5,
               SQUARE=6, POWER=7, LEAD=8, FRACTION=9, STORE=10;
    reg [3:0] state;
    reg aw_full,w_full;
    reg [15:0] aw_addr;
    reg [31:0] w_data;
    reg [3:0] w_strb;
    reg [31:0] taps,active_lanes;
    reg [8:0] tap_index,retired;
    reg read_valid,product_valid;
    reg done,error;
    reg [31:0] error_code,compute_cycles;
    reg [63:0] elapsed_cycles;
    reg signed [15:0] x_q;
    reg signed [15:0] w_q [0:LANES-1];
    reg signed [47:0] accum [0:LANES-1];
    reg signed [31:0] product [0:LANES-1];
    wire issue_read=(state==RUN) && tap_index<taps;
    // Independent simple dual-port banks: synchronous read, byte write enables,
    // and no reset on RAM/read registers. Valid bits drain the read/MAC pipeline.
    wire memory_write=aresetn && aw_full && w_full && !s_axi_bvalid &&
                      (state==IDLE) && (aw_addr[1:0]==0);
    wire sample_write=memory_write && aw_addr>=16'h1000 &&
                      aw_addr<16'h1000+4*MAX_TAPS;
    (* ram_style="block" *) reg [15:0] samples [0:MAX_TAPS-1];
    always @(posedge aclk) begin
        if(sample_write) begin
            if(w_strb[0]) samples[aw_addr[10:2]][7:0]<=w_data[7:0];
            if(w_strb[1]) samples[aw_addr[10:2]][15:8]<=w_data[15:8];
        end
        if(aresetn && issue_read) x_q<=samples[tap_index];
    end
    // Mode 0 preserves the C1/C2 ABI. Modes 1..3 select resident DFT groups.
    reg [1:0] spectral_mode;
    // Three groups of 128 coefficients fill addresses a000..ffff.
    wire [15:0] spectral_offset = aw_addr - 16'ha000;
    wire [8:0] spectral_write_index = {spectral_offset[14:13], spectral_offset[8:2]};
    wire [8:0] spectral_read_index = {spectral_mode - 2'd1, tap_index[6:0]};
    reg [2:0] bin_index;
    reg signed [47:0] real_sum, imag_sum;
    reg [47:0] real_mag, imag_mag;
    reg [5:0] normalize_shift;
    reg [14:0] real_norm, imag_norm;
    reg [29:0] real_square, imag_square;
    reg [30:0] bin_power;
    reg [4:0] power_msb;
    reg [7:0] log_index;
    reg [31:0] spectral_log [0:7];
    wire [47:0] max_mag = real_mag > imag_mag ? real_mag : imag_mag;
    wire [5:0] magnitude_msb = highest_bit48(max_mag);
    wire [38:0] normalized_power = {bin_power, 8'd0} >> power_msb;

    function automatic [5:0] highest_bit48(input [47:0] value);
        integer i;
        begin
            highest_bit48=0;
            for(i=0;i<48;i=i+1) if(value[i]) highest_bit48=i;
        end
    endfunction
    function automatic [4:0] highest_bit31(input [30:0] value);
        integer i;
        begin
            highest_bit31=0;
            for(i=0;i<31;i=i+1) if(value[i]) highest_bit31=i;
        end
    endfunction

    // Q12 fractional log2 of the normalized power, indexed by eight bits.
    // Generated from round(4096 * log2(1 + index / 256)).
    function automatic [11:0] log_fraction(input [7:0] addr);
        case(addr)
          8'd0: log_fraction=12'd0;
          8'd1: log_fraction=12'd23;
          8'd2: log_fraction=12'd46;
          8'd3: log_fraction=12'd69;
          8'd4: log_fraction=12'd92;
          8'd5: log_fraction=12'd114;
          8'd6: log_fraction=12'd137;
          8'd7: log_fraction=12'd159;
          8'd8: log_fraction=12'd182;
          8'd9: log_fraction=12'd204;
          8'd10: log_fraction=12'd226;
          8'd11: log_fraction=12'd249;
          8'd12: log_fraction=12'd271;
          8'd13: log_fraction=12'd293;
          8'd14: log_fraction=12'd315;
          8'd15: log_fraction=12'd336;
          8'd16: log_fraction=12'd358;
          8'd17: log_fraction=12'd380;
          8'd18: log_fraction=12'd402;
          8'd19: log_fraction=12'd423;
          8'd20: log_fraction=12'd445;
          8'd21: log_fraction=12'd466;
          8'd22: log_fraction=12'd487;
          8'd23: log_fraction=12'd508;
          8'd24: log_fraction=12'd530;
          8'd25: log_fraction=12'd551;
          8'd26: log_fraction=12'd572;
          8'd27: log_fraction=12'd593;
          8'd28: log_fraction=12'd613;
          8'd29: log_fraction=12'd634;
          8'd30: log_fraction=12'd655;
          8'd31: log_fraction=12'd675;
          8'd32: log_fraction=12'd696;
          8'd33: log_fraction=12'd716;
          8'd34: log_fraction=12'd737;
          8'd35: log_fraction=12'd757;
          8'd36: log_fraction=12'd778;
          8'd37: log_fraction=12'd798;
          8'd38: log_fraction=12'd818;
          8'd39: log_fraction=12'd838;
          8'd40: log_fraction=12'd858;
          8'd41: log_fraction=12'd878;
          8'd42: log_fraction=12'd898;
          8'd43: log_fraction=12'd918;
          8'd44: log_fraction=12'd937;
          8'd45: log_fraction=12'd957;
          8'd46: log_fraction=12'd977;
          8'd47: log_fraction=12'd996;
          8'd48: log_fraction=12'd1016;
          8'd49: log_fraction=12'd1035;
          8'd50: log_fraction=12'd1054;
          8'd51: log_fraction=12'd1074;
          8'd52: log_fraction=12'd1093;
          8'd53: log_fraction=12'd1112;
          8'd54: log_fraction=12'd1131;
          8'd55: log_fraction=12'd1150;
          8'd56: log_fraction=12'd1169;
          8'd57: log_fraction=12'd1188;
          8'd58: log_fraction=12'd1207;
          8'd59: log_fraction=12'd1226;
          8'd60: log_fraction=12'd1244;
          8'd61: log_fraction=12'd1263;
          8'd62: log_fraction=12'd1282;
          8'd63: log_fraction=12'd1300;
          8'd64: log_fraction=12'd1319;
          8'd65: log_fraction=12'd1337;
          8'd66: log_fraction=12'd1355;
          8'd67: log_fraction=12'd1374;
          8'd68: log_fraction=12'd1392;
          8'd69: log_fraction=12'd1410;
          8'd70: log_fraction=12'd1428;
          8'd71: log_fraction=12'd1446;
          8'd72: log_fraction=12'd1465;
          8'd73: log_fraction=12'd1483;
          8'd74: log_fraction=12'd1500;
          8'd75: log_fraction=12'd1518;
          8'd76: log_fraction=12'd1536;
          8'd77: log_fraction=12'd1554;
          8'd78: log_fraction=12'd1572;
          8'd79: log_fraction=12'd1589;
          8'd80: log_fraction=12'd1607;
          8'd81: log_fraction=12'd1624;
          8'd82: log_fraction=12'd1642;
          8'd83: log_fraction=12'd1659;
          8'd84: log_fraction=12'd1677;
          8'd85: log_fraction=12'd1694;
          8'd86: log_fraction=12'd1712;
          8'd87: log_fraction=12'd1729;
          8'd88: log_fraction=12'd1746;
          8'd89: log_fraction=12'd1763;
          8'd90: log_fraction=12'd1780;
          8'd91: log_fraction=12'd1797;
          8'd92: log_fraction=12'd1814;
          8'd93: log_fraction=12'd1831;
          8'd94: log_fraction=12'd1848;
          8'd95: log_fraction=12'd1865;
          8'd96: log_fraction=12'd1882;
          8'd97: log_fraction=12'd1899;
          8'd98: log_fraction=12'd1915;
          8'd99: log_fraction=12'd1932;
          8'd100: log_fraction=12'd1949;
          8'd101: log_fraction=12'd1965;
          8'd102: log_fraction=12'd1982;
          8'd103: log_fraction=12'd1998;
          8'd104: log_fraction=12'd2015;
          8'd105: log_fraction=12'd2031;
          8'd106: log_fraction=12'd2047;
          8'd107: log_fraction=12'd2064;
          8'd108: log_fraction=12'd2080;
          8'd109: log_fraction=12'd2096;
          8'd110: log_fraction=12'd2112;
          8'd111: log_fraction=12'd2128;
          8'd112: log_fraction=12'd2145;
          8'd113: log_fraction=12'd2161;
          8'd114: log_fraction=12'd2177;
          8'd115: log_fraction=12'd2192;
          8'd116: log_fraction=12'd2208;
          8'd117: log_fraction=12'd2224;
          8'd118: log_fraction=12'd2240;
          8'd119: log_fraction=12'd2256;
          8'd120: log_fraction=12'd2272;
          8'd121: log_fraction=12'd2287;
          8'd122: log_fraction=12'd2303;
          8'd123: log_fraction=12'd2319;
          8'd124: log_fraction=12'd2334;
          8'd125: log_fraction=12'd2350;
          8'd126: log_fraction=12'd2365;
          8'd127: log_fraction=12'd2381;
          8'd128: log_fraction=12'd2396;
          8'd129: log_fraction=12'd2411;
          8'd130: log_fraction=12'd2427;
          8'd131: log_fraction=12'd2442;
          8'd132: log_fraction=12'd2457;
          8'd133: log_fraction=12'd2472;
          8'd134: log_fraction=12'd2488;
          8'd135: log_fraction=12'd2503;
          8'd136: log_fraction=12'd2518;
          8'd137: log_fraction=12'd2533;
          8'd138: log_fraction=12'd2548;
          8'd139: log_fraction=12'd2563;
          8'd140: log_fraction=12'd2578;
          8'd141: log_fraction=12'd2593;
          8'd142: log_fraction=12'd2608;
          8'd143: log_fraction=12'd2622;
          8'd144: log_fraction=12'd2637;
          8'd145: log_fraction=12'd2652;
          8'd146: log_fraction=12'd2667;
          8'd147: log_fraction=12'd2681;
          8'd148: log_fraction=12'd2696;
          8'd149: log_fraction=12'd2711;
          8'd150: log_fraction=12'd2725;
          8'd151: log_fraction=12'd2740;
          8'd152: log_fraction=12'd2754;
          8'd153: log_fraction=12'd2769;
          8'd154: log_fraction=12'd2783;
          8'd155: log_fraction=12'd2798;
          8'd156: log_fraction=12'd2812;
          8'd157: log_fraction=12'd2826;
          8'd158: log_fraction=12'd2841;
          8'd159: log_fraction=12'd2855;
          8'd160: log_fraction=12'd2869;
          8'd161: log_fraction=12'd2883;
          8'd162: log_fraction=12'd2897;
          8'd163: log_fraction=12'd2911;
          8'd164: log_fraction=12'd2926;
          8'd165: log_fraction=12'd2940;
          8'd166: log_fraction=12'd2954;
          8'd167: log_fraction=12'd2968;
          8'd168: log_fraction=12'd2982;
          8'd169: log_fraction=12'd2995;
          8'd170: log_fraction=12'd3009;
          8'd171: log_fraction=12'd3023;
          8'd172: log_fraction=12'd3037;
          8'd173: log_fraction=12'd3051;
          8'd174: log_fraction=12'd3065;
          8'd175: log_fraction=12'd3078;
          8'd176: log_fraction=12'd3092;
          8'd177: log_fraction=12'd3106;
          8'd178: log_fraction=12'd3119;
          8'd179: log_fraction=12'd3133;
          8'd180: log_fraction=12'd3146;
          8'd181: log_fraction=12'd3160;
          8'd182: log_fraction=12'd3174;
          8'd183: log_fraction=12'd3187;
          8'd184: log_fraction=12'd3200;
          8'd185: log_fraction=12'd3214;
          8'd186: log_fraction=12'd3227;
          8'd187: log_fraction=12'd3241;
          8'd188: log_fraction=12'd3254;
          8'd189: log_fraction=12'd3267;
          8'd190: log_fraction=12'd3280;
          8'd191: log_fraction=12'd3294;
          8'd192: log_fraction=12'd3307;
          8'd193: log_fraction=12'd3320;
          8'd194: log_fraction=12'd3333;
          8'd195: log_fraction=12'd3346;
          8'd196: log_fraction=12'd3359;
          8'd197: log_fraction=12'd3373;
          8'd198: log_fraction=12'd3386;
          8'd199: log_fraction=12'd3399;
          8'd200: log_fraction=12'd3412;
          8'd201: log_fraction=12'd3424;
          8'd202: log_fraction=12'd3437;
          8'd203: log_fraction=12'd3450;
          8'd204: log_fraction=12'd3463;
          8'd205: log_fraction=12'd3476;
          8'd206: log_fraction=12'd3489;
          8'd207: log_fraction=12'd3502;
          8'd208: log_fraction=12'd3514;
          8'd209: log_fraction=12'd3527;
          8'd210: log_fraction=12'd3540;
          8'd211: log_fraction=12'd3552;
          8'd212: log_fraction=12'd3565;
          8'd213: log_fraction=12'd3578;
          8'd214: log_fraction=12'd3590;
          8'd215: log_fraction=12'd3603;
          8'd216: log_fraction=12'd3615;
          8'd217: log_fraction=12'd3628;
          8'd218: log_fraction=12'd3640;
          8'd219: log_fraction=12'd3653;
          8'd220: log_fraction=12'd3665;
          8'd221: log_fraction=12'd3678;
          8'd222: log_fraction=12'd3690;
          8'd223: log_fraction=12'd3702;
          8'd224: log_fraction=12'd3715;
          8'd225: log_fraction=12'd3727;
          8'd226: log_fraction=12'd3739;
          8'd227: log_fraction=12'd3751;
          8'd228: log_fraction=12'd3764;
          8'd229: log_fraction=12'd3776;
          8'd230: log_fraction=12'd3788;
          8'd231: log_fraction=12'd3800;
          8'd232: log_fraction=12'd3812;
          8'd233: log_fraction=12'd3824;
          8'd234: log_fraction=12'd3836;
          8'd235: log_fraction=12'd3849;
          8'd236: log_fraction=12'd3861;
          8'd237: log_fraction=12'd3873;
          8'd238: log_fraction=12'd3885;
          8'd239: log_fraction=12'd3896;
          8'd240: log_fraction=12'd3908;
          8'd241: log_fraction=12'd3920;
          8'd242: log_fraction=12'd3932;
          8'd243: log_fraction=12'd3944;
          8'd244: log_fraction=12'd3956;
          8'd245: log_fraction=12'd3968;
          8'd246: log_fraction=12'd3979;
          8'd247: log_fraction=12'd3991;
          8'd248: log_fraction=12'd4003;
          8'd249: log_fraction=12'd4015;
          8'd250: log_fraction=12'd4026;
          8'd251: log_fraction=12'd4038;
          8'd252: log_fraction=12'd4050;
          8'd253: log_fraction=12'd4061;
          8'd254: log_fraction=12'd4073;
          8'd255: log_fraction=12'd4084;
          default: log_fraction=0;
        endcase
    endfunction
    genvar g;
    generate for(g=0;g<LANES;g=g+1) begin: products
        (* ram_style="block" *) reg [15:0] weights [0:MAX_TAPS-1];
        (* ram_style="block" *) reg [15:0] spectral_weights [0:511];
        reg signed [15:0] spectral_q;
        wire spectral_write=memory_write && aw_addr>=16'ha000 &&
                           spectral_offset[12:9]==g;
        wire weight_write=memory_write && aw_addr>=16'h2000+g*16'h800 &&
                          aw_addr<16'h2000+g*16'h800+4*MAX_TAPS;
        always @(posedge aclk) begin
            if(weight_write) begin
                if(w_strb[0]) weights[aw_addr[10:2]][7:0]<=w_data[7:0];
                if(w_strb[1]) weights[aw_addr[10:2]][15:8]<=w_data[15:8];
            end
            if(aresetn && issue_read && spectral_mode==0) w_q[g]<=weights[tap_index];
        end
        always @(posedge aclk) begin
            if(spectral_write) begin
                if(w_strb[0]) spectral_weights[spectral_write_index][7:0]<=w_data[7:0];
                if(w_strb[1]) spectral_weights[spectral_write_index][15:8]<=w_data[15:8];
            end
            if(aresetn && issue_read && spectral_mode!=0)
                spectral_q<=spectral_weights[spectral_read_index];
        end
        always @(posedge aclk) begin
            if(aresetn && read_valid)
                product[g]<=$signed(x_q)*$signed(spectral_mode==0 ? w_q[g] : spectral_q);
        end
    end endgenerate
    wire busy=(state!=IDLE);
    assign irq=done;
    assign s_axi_awready=!aw_full && !s_axi_bvalid;
    assign s_axi_wready=!w_full && !s_axi_bvalid;
    assign s_axi_arready=!s_axi_rvalid;
    integer lane,index,bank;
    always @(posedge aclk) begin
        if(!aresetn) begin
            state<=IDLE;aw_full<=0;w_full<=0;s_axi_bvalid<=0;s_axi_bresp<=0;
            s_axi_rvalid<=0;s_axi_rdata<=0;s_axi_rresp<=0;
            taps<=0;active_lanes<=0;tap_index<=0;retired<=0;done<=0;error<=0;
            read_valid<=0;product_valid<=0;spectral_mode<=0;bin_index<=0;
            error_code<=0;compute_cycles<=0;elapsed_cycles<=0;
            for(lane=0;lane<LANES;lane=lane+1) begin accum[lane]<=0;end
            // RAM deliberately not reset; software must load every used location.
        end else begin
            elapsed_cycles<=elapsed_cycles+1;
            if(busy) compute_cycles<=compute_cycles+1;
            read_valid<=issue_read;
            product_valid<=read_valid;
            if(issue_read) tap_index<=tap_index+1;
            if(state==RUN && product_valid) begin
                for(lane=0;lane<LANES;lane=lane+1)
                    if(lane<active_lanes) accum[lane]<=accum[lane]+{{16{product[lane][31]}},product[lane]};
                retired<=retired+1;
                if(retired+1==taps) begin
                    if(spectral_mode==0) begin state<=IDLE;done<=1;end
                    else begin bin_index<=0;state<=PICK;end
                end
            end
            case(state)
                PICK: begin
                    real_sum<=accum[{bin_index,1'b0}];
                    imag_sum<=accum[{bin_index,1'b1}];
                    state<=MAG;
                end
                MAG: begin
                    real_mag<=real_sum[47] ? -real_sum : real_sum;
                    imag_mag<=imag_sum[47] ? -imag_sum : imag_sum;
                    state<=SCALE;
                end
                SCALE: begin
                    normalize_shift<=magnitude_msb>14 ? magnitude_msb-6'd14 : 0;
                    state<=NORM;
                end
                NORM: begin
                    real_norm<=real_mag >> normalize_shift;
                    imag_norm<=imag_mag >> normalize_shift;
                    state<=SQUARE;
                end
                SQUARE: begin
                    real_square<=real_norm * real_norm;
                    imag_square<=imag_norm * imag_norm;
                    state<=POWER;
                end
                POWER: begin
                    bin_power<={1'b0,real_square}+{1'b0,imag_square};
                    state<=LEAD;
                end
                LEAD: begin power_msb<=highest_bit31(bin_power);state<=FRACTION;end
                FRACTION: begin log_index<=normalized_power[7:0];state<=STORE;end
                STORE: begin
                    spectral_log[bin_index]<=bin_power==0 ? 32'h80000000 :
                        (({26'd0,normalize_shift} * 2 + {27'd0,power_msb}) << 12)
                        + {20'd0,log_fraction(log_index)};
                    if(bin_index==7) begin state<=IDLE;done<=1;end
                    else begin bin_index<=bin_index+1;state<=PICK;end
                end
                default: begin end
            endcase
            if(s_axi_awvalid && s_axi_awready) begin aw_addr<=s_axi_awaddr;aw_full<=1;end
            if(s_axi_wvalid && s_axi_wready) begin w_data<=s_axi_wdata;w_strb<=s_axi_wstrb;w_full<=1;end
            if(s_axi_bvalid && s_axi_bready) s_axi_bvalid<=0;
            if(aw_full && w_full && !s_axi_bvalid) begin
                aw_full<=0;w_full<=0;s_axi_bvalid<=1;s_axi_bresp<=0;
                if(aw_addr[1:0]!=0) s_axi_bresp<=2;
                else if(w_strb==0) begin end
                else if(aw_addr==16'h0000 && w_strb[0] && w_data[1]) begin
                    // Software abort: keep bus transactions and RAM intact.
                    state<=IDLE;done<=0;error<=0;error_code<=0;compute_cycles<=0;
                    read_valid<=0;product_valid<=0;retired<=0;
                end else if(busy) begin s_axi_bresp<=2;error<=1;error_code<=3;end
                else if(aw_addr==16'h0000) begin
                    if(w_strb[0] && w_data[2]) begin done<=0;error<=0;error_code<=0;end
                    if(w_strb[0] && w_data[0]) begin
                        done<=0;error<=0;error_code<=0;compute_cycles<=0;
                        if(taps==0 || taps>MAX_TAPS) begin error<=1;error_code<=1;end
                        else if(active_lanes==0 || active_lanes>LANES ||
                                (spectral_mode!=0 && (taps!=128 || active_lanes!=16))) begin error<=1;error_code<=2;end
                        else begin
                            for(lane=0;lane<LANES;lane=lane+1) accum[lane]<=0;
                            tap_index<=0;retired<=0;read_valid<=0;product_valid<=0;state<=RUN;
                        end
                    end
                end else if(aw_addr==16'h002c) begin
                    if(w_strb==4'hf && w_data<=3 && LANES==16 && MAX_TAPS>=128)
                        spectral_mode<=w_data[1:0];
                    else s_axi_bresp<=2;
                end else if(aw_addr>=16'ha000 && spectral_offset[12:9]<LANES) begin
                    // Dedicated resident coefficient banks.
                end else if(aw_addr==16'h0008 || aw_addr==16'h000c) begin
                    if(w_strb!=4'hf) s_axi_bresp<=2;
                    else if(aw_addr==16'h0008) taps<=w_data;
                    else active_lanes<=w_data;
                end else if(aw_addr>=16'h1000 && aw_addr<16'h1000+4*MAX_TAPS) begin
                    index=(aw_addr-16'h1000)>>2;
                    // RAM writes are implemented in the independent bank process.
                end else if(aw_addr>=16'h2000 && aw_addr<16'h2000+LANES*16'h800) begin
                    bank=(aw_addr-16'h2000)>>11;index=((aw_addr-16'h2000)&16'h7ff)>>2;
                    if(index>=MAX_TAPS) s_axi_bresp<=2;
                    // Valid writes are handled by the selected bank process.
                end else s_axi_bresp<=2;
            end
            if(s_axi_rvalid && s_axi_rready) s_axi_rvalid<=0;
            if(s_axi_arvalid && s_axi_arready) begin
                s_axi_rvalid<=1;s_axi_rdata<=0;s_axi_rresp<=0;
                if(s_axi_araddr[1:0]!=0) s_axi_rresp<=2;
                else case(s_axi_araddr)
                    16'h0004:s_axi_rdata<={29'd0,error,done,busy};
                    16'h0008:s_axi_rdata<=taps;
                    16'h000c:s_axi_rdata<=active_lanes;
                    16'h0010:s_axi_rdata<=compute_cycles;
                    16'h0014:s_axi_rdata<=error_code;
                    16'h0018:s_axi_rdata<=elapsed_cycles[31:0];
                    16'h001c:s_axi_rdata<=elapsed_cycles[63:32];
                    16'h0020:s_axi_rdata<=32'h4e450101; // NE ABI 1.1
                    16'h0024:s_axi_rdata<=LANES;
                    16'h0028:s_axi_rdata<=32'h43335001;
                    16'h002c:s_axi_rdata<={30'd0,spectral_mode};
                    default: begin
                        if(s_axi_araddr>=16'h1900 && s_axi_araddr<16'h1920 && !busy)
                            s_axi_rdata<=spectral_log[s_axi_araddr[4:2]];
                        else if(s_axi_araddr>=16'h1800 && s_axi_araddr<16'h1800+LANES*8 && !busy) begin
                            index=(s_axi_araddr-16'h1800)>>3;
                            if(s_axi_araddr[2]) s_axi_rdata<={{16{accum[index][47]}},accum[index][47:32]};
                            else s_axi_rdata<=accum[index][31:0];
                        end else s_axi_rresp<=2;
                    end
                endcase
            end
        end
    end
endmodule
