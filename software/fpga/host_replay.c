// Host-only batch shim, shared core execution identical to board_main's per-sample loop.
#include "neuroedge_runtime.h"
#include <math.h>
// Independent fixed-point emulation used by the host replay, never by board C3.
static unsigned highest_bit(uint64_t x) {
    unsigned n=0;
    while(x>1){x>>=1;n++;}
    return n;
}

static int32_t q12_log_power(int64_t re,int64_t im) {
    uint64_t a=re<0?-re:re,b=im<0?-im:im;
    unsigned lead=highest_bit(a>b?a:b),shift=lead>14?lead-14:0;
    a>>=shift;b>>=shift;
    uint64_t p=a*a+b*b;
    if(!p)return INT32_MIN;
    unsigned m=highest_bit(p),index=(unsigned)(((p<<8)>>m)&255);
    return (int32_t)((2*shift+m)*4096)+(int32_t)lround(4096*log2(1+index/256.0));
}

static int log_frame_sw(void *ctx,const int16_t *x,const int16_t *kernels,int32_t *out,int load){
    for(int c=0;c<18;c++)for(int g=0;g<3;g++){
        int64_t sums[16];
        int rc=ne_dot_sw(ctx,x+c*128,kernels+g*16*128,128,16,sums,load);
        if(rc)return rc;
        for(int k=0;k<8;k++)out[c*24+g*8+k]=q12_log_power(sums[2*k],sums[2*k+1]);
    }
    return 0;
}

int ne_replay_counts_partition(const int16_t *input,unsigned samples,float *scores,int *alarms,
                               unsigned *ends,unsigned capacity,int spectral_mode){
    ne_reset();unsigned count=0;
    for(unsigned n=0;n<samples;n++){
        float logits[2],score;int alarm;
        int rc=spectral_mode==2 ?
            ne_push_counts_c3(input+n*18,logits,&score,&alarm,ne_dot_sw,log_frame_sw,0) :
            ne_push_counts_partition(input+n*18,logits,&score,&alarm,ne_dot_sw,spectral_mode?ne_dot_sw:0,0);
        if(rc<0)return rc;
        if(rc){if(count>=capacity)return -99;scores[count]=score;alarms[count]=alarm;ends[count]=n+1;count++;}
    }
    return (int)count;
}

int ne_replay_counts(const int16_t *input,unsigned samples,float *scores,int *alarms,unsigned *ends,unsigned capacity){
    return ne_replay_counts_partition(input,samples,scores,alarms,ends,capacity,0);
}
