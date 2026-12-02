`timescale 1ns/1ps
module tb_sce_axi;
    reg clk=0;always #5 clk=~clk;
    reg resetn=0;
    reg [15:0] awaddr=0,araddr=0;
    reg awvalid=0,wvalid=0,bready=0,arvalid=0,rready=0;
    wire awready,wready,bvalid,arready,rvalid,irq;
    reg [31:0] wdata=0;reg [3:0] wstrb=0;
    wire [31:0] rdata;wire [1:0] bresp,rresp;
    sce_bd_wrapper dut(clk,resetn,awaddr,awvalid,awready,wdata,wstrb,wvalid,wready,
        bresp,bvalid,bready,araddr,arvalid,arready,rdata,rresp,rvalid,rready,irq);
    integer seed=695011,random_unused;
    integer f,logfile,rc,cases=0,taps,lanes,t,l,x,watchdog,phase;
    reg signed [63:0] expected[0:15],actual;
    reg [31:0] lo,hi,status,cycles,saved;
    reg [1:0] saved_resp;
    task write_axi(input [15:0] addr,input [31:0] data,input [3:0] strobe,input [1:0] response);
        integer da,dw,stall;
        begin
            da=$urandom_range(0,4);dw=$urandom_range(0,4);stall=$urandom_range(0,4);
            fork
                begin
                    repeat(da) @(negedge clk);@(negedge clk);awaddr=addr;awvalid=1;
                    do @(posedge clk);while(!awready);
                    @(negedge clk);awvalid=0;
                end
                begin
                    repeat(dw) @(negedge clk);@(negedge clk);wdata=data;wstrb=strobe;wvalid=1;
                    do @(posedge clk);while(!wready);
                    @(negedge clk);wvalid=0;
                end
            join
            wait(bvalid);saved_resp=bresp;
            repeat(stall) begin @(negedge clk);if(!bvalid || bresp!==saved_resp)$fatal(1,"B response changed under stall");end
            if(bresp!==response)$fatal(1,"BRESP addr %h got %h expected %h",addr,bresp,response);
            @(negedge clk);bready=1;@(posedge clk);@(negedge clk);bready=0;
        end
    endtask
    task read_axi(input [15:0] addr,output [31:0] data,input [1:0] response);
        integer stall;
        begin
            stall=$urandom_range(0,5);
            @(negedge clk);araddr=addr;arvalid=1;
            do @(posedge clk);while(!arready);
            @(negedge clk);arvalid=0;
            wait(rvalid);saved=rdata;saved_resp=rresp;
            repeat(stall) begin @(negedge clk);if(!rvalid || rdata!==saved || rresp!==saved_resp)$fatal(1,"R changed under stall");end
            if(rresp!==response)$fatal(1,"RRESP addr %h",addr);
            data=rdata;@(negedge clk);rready=1;@(posedge clk);@(negedge clk);rready=0;
        end
    endtask
    task check_spectral;
        integer sf,g,l,n,value,pattern,group_bin,code;
        reg [31:0] result, expected_log;
        begin
            read_axi('h28,result,0);
            if(result!==32'h43335001)$fatal(1,"C3 capability");
            write_axi('h2c,4,15,2);
            sf=$fopen("build/fpga-c1/c3-vectors.txt","r");
            if(!sf)$fatal(1,"missing C3 vectors");
            for(g=0;g<3;g=g+1)for(l=0;l<16;l=l+1)for(n=0;n<128;n=n+1)begin
                code=$fscanf(sf,"%d",value);
                if(code!=1)$fatal(1,"short coefficient vectors");
                write_axi('ha000+g*'h2000+l*'h200+n*4,value,3,0);
            end
            for(pattern=0;pattern<4;pattern=pattern+1)begin
                for(n=0;n<128;n=n+1)begin
                    code=$fscanf(sf,"%d",value);
                    if(code!=1)$fatal(1,"short frame vectors");
                    write_axi('h1000+n*4,value,3,0);
                end
                write_axi('h8,128,15,0);write_axi('hc,16,15,0);
                for(g=0;g<3;g=g+1)begin
                    write_axi('h2c,g+1,15,0);
                    write_axi(0,1,15,0);wait(irq);
                    read_axi('h10,result,0);if(result!==202)$fatal(1,"C3 cycles %d",result);
                    for(group_bin=0;group_bin<8;group_bin=group_bin+1)begin
                        code=$fscanf(sf,"%h",expected_log);
                        read_axi('h1900+group_bin*4,result,0);
                        if(code!=1 || result!==expected_log)
                            $fatal(1,"C3 frame %d group %d bin %d got %h expected %h",
                                   pattern,g,group_bin,result,expected_log);
                    end
                end
            end
            write_axi('h2c,0,15,0);
            $fclose(sf);
            $display("PASS: 96 C3 spectral bins; resident groups, zero and signed extremes; 202 cycles/group");
        end
    endtask
    initial begin #1000000000;$fatal(1,"simulation watchdog");end
    initial begin
        random_unused=$urandom(seed);
        repeat(5) @(negedge clk);resetn=1;
        read_axi('h20,lo,0);if(lo!==32'h4e450101)$fatal(1,"ABI");
        write_axi('h8,0,15,0);write_axi('hc,16,15,0);write_axi(0,1,15,0);
        read_axi('h14,lo,0);if(lo!=1)$fatal(1,"invalid taps not rejected");
        write_axi(0,4,15,0);write_axi('h8,1,15,0);write_axi('hc,0,15,0);write_axi(0,1,15,0);
        read_axi('h14,lo,0);if(lo!=2)$fatal(1,"invalid lanes not rejected");
        write_axi('h8,1,1,2);write_axi('h1001,0,15,2);read_axi('hffff,lo,2);
        // Byte strobes combine to signed -1; zero strobe must not start work.
        write_axi('h1000,'h00ff,1,0);write_axi('h1000,'hff00,2,0);
        write_axi('h2000,7,3,0);write_axi('h8,1,15,0);write_axi('hc,1,15,0);
        write_axi(0,1,0,0);write_axi(0,1,15,0);wait(irq);
        read_axi('h1800,lo,0);read_axi('h1804,hi,0);
        if({hi,lo}!==64'hfffffffffffffff9)$fatal(1,"byte strobe/sign error");
        // Busy command rejection and abort. Previous memory contents are retained.
        write_axi('h8,288,15,0);write_axi(0,1,15,0);
        write_axi('h1000,1,15,2);write_axi(0,1,15,2);read_axi('h1800,lo,2);
        write_axi(0,2,15,0);read_axi(4,status,0);if(status!=0)$fatal(1,"abort");
        write_axi(0,1,15,0);repeat(4)@(negedge clk);resetn=0;
        repeat(3)@(negedge clk);resetn=1;read_axi(4,status,0);if(status!=0)$fatal(1,"reset during work");
        // Reset at pipeline fill, multiply, accumulate, and final drain boundaries.
        // Drive START without waiting for its response, since reset cancels it.
        for(phase=0;phase<6;phase=phase+1) begin
            write_axi('h8,288,15,0);write_axi('hc,1,15,0);
            @(negedge clk);awaddr=0;awvalid=1;wdata=1;wstrb=15;wvalid=1;bready=1;
            @(posedge clk);@(negedge clk);awvalid=0;wvalid=0;
            wait(dut.core.busy);
            if(phase<4) repeat(phase+1) @(negedge clk);
            else begin wait(dut.core.tap_index==288);repeat(phase-3) @(negedge clk);end
            resetn=0;bready=0;
            repeat(3)@(negedge clk);resetn=1;
            repeat(4)@(negedge clk);
            read_axi(4,status,0);if(status!=0)$fatal(1,"pipeline reset phase %d",phase);
            write_axi('h8,1,15,0);write_axi('hc,1,15,0);
            write_axi('h1000,-11,3,0);write_axi('h2000,13,3,0);
            write_axi(0,1,15,0);wait(irq);
            read_axi('h1800,lo,0);read_axi('h1804,hi,0);
            if({hi,lo}!==-64'sd143)$fatal(1,"stale product after reset phase %d",phase);
        end
        check_spectral();
        f=$fopen("build/fpga-c1/vectors.txt","r");if(!f)$fatal(1,"missing vectors");
        logfile=$fopen("build/fpga-c1/rtl_cycles.csv","w");
        $fdisplay(logfile,"case,taps,lanes,compute_cycles,source");
        while(!$feof(f)) begin
            rc=$fscanf(f,"%d %d",taps,lanes);
            if(rc==2) begin
                write_axi('h8,taps,15,0);write_axi('hc,lanes,15,0);
                for(t=0;t<taps;t=t+1)begin rc=$fscanf(f,"%d",x);write_axi('h1000+t*4,x,3,0);end
                for(l=0;l<lanes;l=l+1)for(t=0;t<taps;t=t+1)begin rc=$fscanf(f,"%d",x);write_axi('h2000+l*'h800+t*4,x,3,0);end
                for(l=0;l<16;l=l+1)begin expected[l]=0;if(l<lanes)rc=$fscanf(f,"%d",expected[l]);end
                write_axi(0,1,15,0);watchdog=0;status=1;
                while(status[0])begin read_axi(4,status,0);watchdog=watchdog+1;if(watchdog>1000)$fatal(1,"command timeout");end
                if(status!==2)$fatal(1,"status %h",status);
                read_axi('h10,cycles,0);if(cycles!=taps+2)$fatal(1,"cycle count %d vs %d",cycles,taps+2);
                for(l=0;l<16;l=l+1)begin
                    read_axi('h1800+l*8,lo,0);read_axi('h1804+l*8,hi,0);actual={hi,lo};
                    if(actual!==expected[l])$fatal(1,"case %d lane %d got %d expected %d",cases,l,actual,expected[l]);
                end
                // Restart with resident operands; no RAM reload or reset between commands.
                write_axi(0,1,15,0);wait(irq);
                for(l=0;l<16;l=l+1)begin
                    read_axi('h1800+l*8,lo,0);read_axi('h1804+l*8,hi,0);
                    if({hi,lo}!==expected[l])$fatal(1,"resident restart case %d lane %d",cases,l);
                end
                $fdisplay(logfile,"%0d,%0d,%0d,%0d,rtl_simulation",cases,taps,lanes,cycles);cases=cases+1;
            end
        end
        $fclose(f);$fclose(logfile);$display("PASS: %0d AXI/RTL commands; randomized AW/W and B/R stalls; abort/reset/error tests",cases);$finish;
    end
endmodule
