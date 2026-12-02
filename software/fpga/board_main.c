// Build in a standalone MicroBlaze Vitis application; link code/data/heap in DDR.
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "xil_io.h"
#include "xil_cache.h"
#include "neuroedge_runtime.h"
#include "sce_driver.h"
#include "generated/replay_config.h"
#ifndef NE_SCE_BASE
#define NE_SCE_BASE 0x44a00000u
#endif
#define NE_INPUT_BASE 0x81000000u
#define NE_CLOCK_HZ 100000000u
#define NE_MAX_DECISIONS 3600
#ifndef NE_MODE_COUNT
#define NE_MODE_COUNT 2
#endif
static float baseline[NE_MAX_DECISIONS][2];
static int baseline_alarm[NE_MAX_DECISIONS];
static uint64_t transfer,compute,readback;
static uint32_t io_read(void *ctx,uint32_t offset){return Xil_In32((UINTPTR)ctx+offset);}
static void io_write(void *ctx,uint32_t offset,uint32_t value){Xil_Out32((UINTPTR)ctx+offset,value);}
static int measured_dot(void *ctx,const int16_t *x,const int16_t *w,int taps,int lanes,int64_t *out,int load){
    sce_device *d=ctx;int rc=sce_dot_hw(ctx,x,w,taps,lanes,out,load);
    transfer+=d->last_transfer_cycles;compute+=d->last_compute_cycles;readback+=d->last_readback_cycles;return rc;
}
static int measured_frame(void *ctx,const int16_t *x,const int16_t *w,int32_t *out,int load){
    sce_device *d=ctx;int rc=sce_log_frame_hw(ctx,x,w,out,load);
    transfer+=d->last_transfer_cycles;compute+=d->last_compute_cycles;readback+=d->last_readback_cycles;return rc;
}
int main(void){
    // SCE address is outside the cached DDR region. No DMA coherency in C1 PIO.
    sce_device dev={(void *)(UINTPTR)NE_SCE_BASE,io_read,io_write,100000,0,0,0};
    if(sce_init(&dev)){printf("ERROR,SCE ABI or initialization\n");return 1;}
    Xil_ICacheEnable();Xil_DCacheEnable();
    const volatile uint8_t *input=(const volatile uint8_t *)(UINTPTR)NE_INPUT_BASE;
    printf("config,decision,total_cycles,transfer_cycles,mac_cycles,readback_cycles,other_cycles,clock_hz,match,source\n");
    for(int mode=0;mode<NE_MODE_COUNT;mode++){
        ne_reset();int decision=0;uint64_t begin=sce_ticks(&dev);transfer=compute=readback=0;
        for(unsigned n=0;n<NE_INPUT_SAMPLES;n++){
            int16_t sample[18];for(int c=0;c<18;c++){unsigned address=(n*18+c)*2;uint16_t v=input[address]|((uint16_t)input[address+1]<<8);sample[c]=(v&0x8000)?(int16_t)(-1-(int32_t)(uint16_t)~v):(int16_t)v;}
            float logits[2],score;int alarm;
            int ready=mode==3 ? ne_push_counts_c3(sample,logits,&score,&alarm,measured_dot,measured_frame,&dev) :
                      ne_push_counts_partition(sample,logits,&score,&alarm,mode?measured_dot:ne_dot_sw,
                                                  mode==2?measured_dot:0,mode?&dev:0);
            if(ready<0){printf("ERROR,runtime,%d\n",ready);return 2;}
            if(ready){
                uint64_t total=sce_ticks(&dev)-begin;
                if(decision>=NE_MAX_DECISIONS){printf("ERROR,too many decisions\n");return 3;}
                int match=1;
                if(!mode){memcpy(baseline[decision],logits,sizeof(logits));baseline_alarm[decision]=alarm;}
                else {
                    match=baseline_alarm[decision]==alarm;
                    if(mode==1)match=match && !memcmp(baseline[decision],logits,sizeof(logits));
                }
                if(!match && mode==1){printf("ERROR,C0_C1_mismatch,%d\n",decision);return 4;}
                if(decision>=50 && decision<250){
                    uint64_t accounted=transfer+compute+readback;
                    if(accounted>total){printf("ERROR,cycle accounting\n");return 5;}
                    printf("C%d,%d,%llu,%llu,%llu,%llu,%llu,%u,%d,board\n",mode,decision,
                        (unsigned long long)total,(unsigned long long)transfer,(unsigned long long)compute,
                        (unsigned long long)readback,(unsigned long long)(total-accounted),NE_CLOCK_HZ,match);
                }
                // Human-readable detector output; UART remains outside timing.
                printf("EEG,C%d,%d,score_ppm=%lu,alarm=%d\n",mode,decision,
                       (unsigned long)(score*1000000.0f+0.5f),alarm);
                decision++;transfer=compute=readback=0;begin=sce_ticks(&dev);
            }
        }
        if(mode==3)printf("PASS,C3,%d resident spectral power/log replay decisions\n",decision);
        else if(mode==2)printf("PASS,C2,%d quantized spectral replay decisions\n",decision);
        else printf("PASS,C%d,%d bit-exact replay decisions\n",mode,decision);
    }
    return 0;
}
