#include "sce_driver.h"
uint64_t sce_ticks(sce_device *d){
    uint32_t a,b,lo;
    do {a=d->read(d->io,0x1c);lo=d->read(d->io,0x18);b=d->read(d->io,0x1c);}while(a!=b);
    return ((uint64_t)a<<32)|lo;
}
int sce_init(sce_device *d){
    if(!d || !d->read || !d->write || !d->timeout_polls)return -1;
    if(d->read(d->io,0x20)!=0x4e450101 || d->read(d->io,0x24)!=16)return -2;
    d->write(d->io,0,2);return 0;
}
int sce_dot_hw(void *context,const int16_t *x,const int16_t *w,int taps,int lanes,int64_t *result,int load){
    sce_device *d=(sce_device *)context;
    if(!d || !x || !w || !result || taps<1 || taps>288 || lanes<1 || lanes>16)return -1;
    if(d->read(d->io,4)&1)return -3;
    uint64_t begin=sce_ticks(d);
    d->write(d->io,8,(uint32_t)taps);d->write(d->io,12,(uint32_t)lanes);
    if(load)for(int l=0;l<lanes;l++)for(int t=0;t<taps;t++)d->write(d->io,0x2000+l*0x800+t*4,(uint16_t)w[l*taps+t]);
    for(int t=0;t<taps;t++)d->write(d->io,0x1000+t*4,(uint16_t)x[t]);
    d->last_transfer_cycles=sce_ticks(d)-begin;
    d->write(d->io,0,1);
    uint32_t status=0,polls=0;
    do {status=d->read(d->io,4);if(++polls>d->timeout_polls){d->write(d->io,0,2);return -4;}}while(status&1);
    if((status&6)!=2)return -5;
    d->last_compute_cycles=d->read(d->io,16);
    begin=sce_ticks(d);
    for(int l=0;l<lanes;l++){
        uint32_t lo=d->read(d->io,0x1800+l*8),hi=d->read(d->io,0x1804+l*8);
        // Core sign-extends its 48-bit result; avoid implementation-defined unsigned->signed cast.
        uint64_t bits=((uint64_t)hi<<32)|lo;
        result[l]=(hi&0x80000000u)?-1-(int64_t)(~bits):(int64_t)bits;
    }
    d->last_readback_cycles=sce_ticks(d)-begin;
    return 0;
}
