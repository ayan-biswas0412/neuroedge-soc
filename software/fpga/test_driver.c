#include "sce_driver.h"
#include <assert.h>
#include <stdio.h>
#include <string.h>
typedef struct {int16_t x[288],w[16][288];int64_t result[16];uint32_t taps,lanes,status,cycles;uint64_t clock;int hang,fail;} mock;
static mock m;
static uint32_t read_reg(void *ctx,uint32_t addr){
    mock *p=ctx;p->clock+=3;
    switch(addr){case 0x20:return 0x4e450101;case 0x24:return 16;case 4:return p->status;
        case 16:return p->cycles;case 0x18:return (uint32_t)p->clock;case 0x1c:return (uint32_t)(p->clock>>32);}
    if(addr>=0x1800 && addr<0x1880){uint64_t v=(uint64_t)p->result[(addr-0x1800)/8];return (addr&4)?(uint32_t)(v>>32):(uint32_t)v;}
    assert(0);return 0;
}
static void write_reg(void *ctx,uint32_t addr,uint32_t value){
    mock *p=ctx;p->clock+=3;
    if(addr==8)p->taps=value;
    else if(addr==12)p->lanes=value;
    else if(addr==0){
        if(value==2){p->status=0;return;}
        assert(value==1);
        if(p->hang){p->status=1;return;}
        if(p->fail){p->status=4;return;}
        for(unsigned l=0;l<p->lanes;l++){p->result[l]=0;for(unsigned t=0;t<p->taps;t++)p->result[l]+=(int64_t)p->x[t]*p->w[l][t];}
        p->status=2;p->cycles=p->taps*2;p->clock+=p->cycles;
    }else if(addr>=0x1000 && addr<0x1480)p->x[(addr-0x1000)/4]=(int16_t)(uint16_t)value;
    else if(addr>=0x2000 && addr<0xa000)p->w[(addr-0x2000)/0x800][((addr-0x2000)%0x800)/4]=(int16_t)(uint16_t)value;
    else assert(0);
}
#ifndef SCE_DRIVER_TEST_NO_MAIN
int main(void){
    sce_device d={&m,read_reg,write_reg,32,0,0,0};assert(sce_init(&d)==0);
    int16_t x[288],w[16*288];int64_t out[16];
    for(int t=0;t<288;t++)x[t]=(t%2)?-32768:32767;
    for(int i=0;i<16*288;i++)w[i]=(i%3)?-32768:32767;
    assert(sce_dot_hw(&d,x,w,288,16,out,1)==0);
    for(int l=0;l<16;l++){int64_t expected=0;for(int t=0;t<288;t++)expected+=(int64_t)x[t]*w[l*288+t];assert(expected==out[l]);}
    assert(d.last_compute_cycles==576);
    x[0]=0;assert(sce_dot_hw(&d,x,w,288,16,out,0)==0);
    m.clock=0xfffffff8ull;uint64_t tick=sce_ticks(&d);assert(tick>=0x100000000ull);
    m.status=1;assert(sce_dot_hw(&d,x,w,288,16,out,0)==-3);assert(sce_init(&d)==0);
    m.hang=1;assert(sce_dot_hw(&d,x,w,288,16,out,0)==-4);assert(m.status==0);m.hang=0;
    m.fail=1;assert(sce_dot_hw(&d,x,w,288,16,out,0)==-5);
    assert(sce_dot_hw(&d,x,w,289,16,out,0)==-1);
    puts("PASS: host driver sign extension, weight reuse, coherent timer, busy/error/timeout/abort");return 0;
}

#endif
