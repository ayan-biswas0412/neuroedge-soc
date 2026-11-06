// Host-only batch shim, shared core execution identical to board_main's per-sample loop.
#include "neuroedge_runtime.h"
int ne_replay_counts(const int16_t *input,unsigned samples,float *scores,int *alarms,unsigned *ends,unsigned capacity){
    ne_reset();unsigned count=0;
    for(unsigned n=0;n<samples;n++){
        float logits[2],score;int alarm;
        int rc=ne_push_counts(input+n*18,logits,&score,&alarm,ne_dot_sw,0);
        if(rc<0)return rc;
        if(rc){if(count>=capacity)return -99;scores[count]=score;alarms[count]=alarm;ends[count]=n+1;count++;}
    }
    return (int)count;
}
