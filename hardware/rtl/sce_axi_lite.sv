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
    localparam IDLE=0, LOAD=1, MAC=2;
    reg [1:0] state;
    reg aw_full,w_full;
    reg [15:0] aw_addr;
    reg [31:0] w_data;
    reg [3:0] w_strb;
    reg [31:0] taps,active_lanes;
    reg [8:0] tap_index;
    reg done,error;
    reg [31:0] error_code,compute_cycles;
    reg [63:0] elapsed_cycles;
    reg signed [15:0] x_q;
    reg signed [15:0] w_q [0:LANES-1];
    reg signed [47:0] accum [0:LANES-1];
    wire signed [31:0] product [0:LANES-1];
    // Independent simple dual-port banks: synchronous read, byte write enables,
    // and no reset on RAM/read registers. LOAD always precedes consumption.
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
        if(aresetn && state==LOAD) x_q<=samples[tap_index];
    end
    genvar g;
    generate for(g=0;g<LANES;g=g+1) begin: products
        (* ram_style="block" *) reg [15:0] weights [0:MAX_TAPS-1];
        wire weight_write=memory_write && aw_addr>=16'h2000+g*16'h800 &&
                          aw_addr<16'h2000+g*16'h800+4*MAX_TAPS;
        always @(posedge aclk) begin
            if(weight_write) begin
                if(w_strb[0]) weights[aw_addr[10:2]][7:0]<=w_data[7:0];
                if(w_strb[1]) weights[aw_addr[10:2]][15:8]<=w_data[15:8];
            end
            if(aresetn && state==LOAD) w_q[g]<=weights[tap_index];
        end
        assign product[g]=$signed(x_q)*$signed(w_q[g]);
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
            taps<=0;active_lanes<=0;tap_index<=0;done<=0;error<=0;
            error_code<=0;compute_cycles<=0;elapsed_cycles<=0;
            for(lane=0;lane<LANES;lane=lane+1) begin accum[lane]<=0;end
            // RAM deliberately not reset; software must load every used location.
        end else begin
            elapsed_cycles<=elapsed_cycles+1;
            if(busy) compute_cycles<=compute_cycles+1;
            case(state)
                LOAD: begin
                    state<=MAC;
                end
                MAC: begin
                    for(lane=0;lane<LANES;lane=lane+1)
                        if(lane<active_lanes) accum[lane]<=accum[lane]+{{16{product[lane][31]}},product[lane]};
                    if(tap_index+1==taps) begin state<=IDLE;done<=1;end
                    else begin tap_index<=tap_index+1;state<=LOAD;end
                end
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
                end else if(busy) begin s_axi_bresp<=2;error<=1;error_code<=3;end
                else if(aw_addr==16'h0000) begin
                    if(w_strb[0] && w_data[2]) begin done<=0;error<=0;error_code<=0;end
                    if(w_strb[0] && w_data[0]) begin
                        done<=0;error<=0;error_code<=0;compute_cycles<=0;
                        if(taps==0 || taps>MAX_TAPS) begin error<=1;error_code<=1;end
                        else if(active_lanes==0 || active_lanes>LANES) begin error<=1;error_code<=2;end
                        else begin
                            for(lane=0;lane<LANES;lane=lane+1) accum[lane]<=0;
                            tap_index<=0;state<=LOAD;
                        end
                    end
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
                    default: begin
                        if(s_axi_araddr>=16'h1800 && s_axi_araddr<16'h1800+LANES*8 && !busy) begin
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
