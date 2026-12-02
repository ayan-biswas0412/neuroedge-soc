// Host-only batch shim, shared core execution identical to board_main's per-sample loop.
#include "neuroedge_runtime.h"
int ne_replay_counts_partition(const int16_t *input,unsigned samples,float *scores,int *alarms,
                               unsigned *ends,unsigned capacity,int c2){
    ne_reset();unsigned count=0;
    for(unsigned n=0;n<samples;n++){
        float logits[2],score;int alarm;
        int rc=ne_push_counts_partition(input+n*18,logits,&score,&alarm,ne_dot_sw,c2?ne_dot_sw:0,0);
        if(rc<0)return rc;
        if(rc){if(count>=capacity)return -99;scores[count]=score;alarms[count]=alarm;ends[count]=n+1;count++;}
    }
    return (int)count;
}

int ne_replay_counts(const int16_t *input,unsigned samples,float *scores,int *alarms,unsigned *ends,unsigned capacity){
    return ne_replay_counts_partition(input,samples,scores,alarms,ends,capacity,0);
}
