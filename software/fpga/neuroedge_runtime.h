#ifndef NEUROEDGE_RUNTIME_H
#define NEUROEDGE_RUNTIME_H
#include <stdint.h>
// Frame callback: channel-major input (18x128), kernel-major weights (48x128),
// and channel-major log2 power (18x24), signed Q12 or INT32_MIN for zero.
typedef int (*ne_log_frame_fn)(void *,const int16_t *,const int16_t *,int32_t *,int);
typedef int (*ne_dot_fn)(void *,const int16_t *,const int16_t *,int,int,int64_t *,int);
typedef struct {int ci,co;const int16_t *weights;const float *weight_scale,*bias,*se_w1,*se_b1,*se_w2,*se_b2;} ne_layer;
int ne_dot_sw(void *,const int16_t *,const int16_t *,int,int,int64_t *,int);
// Static workspace: single inference stream, not reentrant.
int ne_infer(const float *features,float logits[2],ne_dot_fn dot,void *context);
void ne_reset(void);
// One time sample, 18 channels, at 256 Hz. 1=decision, 0=warming/accumulating, negative=error.
int ne_push_counts(const int16_t samples[18],float logits[2],float *score,int *alarm,ne_dot_fn dot,void *context);
// Optional spectral callback uses quantized DFT operands; null retains the float DFT.
int ne_push_counts_partition(const int16_t[18],float[2],float *,int *,ne_dot_fn,ne_dot_fn,void *);
int ne_push_counts_c3(const int16_t[18],float[2],float *,int *,ne_dot_fn,ne_log_frame_fn,void *);
#endif
