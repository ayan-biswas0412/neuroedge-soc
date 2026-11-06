// Run before loading replay.bin: deliberately overwrites the replay buffer only.
#include <stdint.h>
#include <stdio.h>
#include "xil_cache.h"
#include "generated/replay_config.h"
#define INPUT_BASE 0x81000000u
static uint32_t pattern(uint32_t i, unsigned pass) {
    if(pass==0) return 0x55555555u;
    if(pass==1) return 0xaaaaaaaau;
    return (i*0x9e3779b9u)^0xa5a5a5a5u;
}
int main(void) {
    volatile uint32_t *p=(volatile uint32_t *)(uintptr_t)INPUT_BASE;
    const uint32_t words=(NE_INPUT_SAMPLES*18u*2u)/4u;
    Xil_DCacheFlush(); Xil_DCacheDisable();
    for(unsigned pass=0;pass<3;pass++) {
        for(uint32_t i=0;i<words;i++) p[i]=pattern(i,pass);
        for(uint32_t i=0;i<words;i++) {
            uint32_t actual=p[i],expected=pattern(i,pass);
            if(actual!=expected) {
                printf("ERROR,DDR,pass=%u,address=%08lx,expected=%08lx,actual=%08lx\n",
                       pass,(unsigned long)(INPUT_BASE+4u*i),
                       (unsigned long)expected,(unsigned long)actual);
                return 1;
            }
        }
        printf("PASS,DDR,pass=%u,bytes=%lu\n",pass,(unsigned long)(4u*words));
    }
    printf("PASS,DDR_REPLAY_REGION,reload replay.bin before EEG execution\n");
    return 0;
}
