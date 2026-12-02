#include "neuroedge_runtime.h"
#include <math.h>
#include <string.h>
#include "generated/model.h"
static float a[13824],b[13824];
static int16_t quantized[13824],window[288];
static float filter_state[18][3][4],ring[18][128],logs_ring[18][24][32],feature_buffer[13824];
static unsigned received,frames,alarm_count,alarm_pos;
static int alarm_history[5];
int ne_dot_sw(void *ctx,const int16_t *x,const int16_t *w,int taps,int lanes,int64_t *out,int load){
    (void)ctx;(void)load;
    if(taps<1 || taps>288 || lanes<1 || lanes>16)return -1;
    for(int l=0;l<lanes;l++){int64_t sum=0;for(int t=0;t<taps;t++)sum+=(int64_t)x[t]*w[l*taps+t];out[l]=sum;}
    return 0;
}
int ne_infer(const float *features,float logits[2],ne_dot_fn dot,void *ctx){
    if(!features || !logits || !dot)return -1;
    memcpy(a,features,13824*sizeof(float));int h=24,w=32;
    for(int stage=0;stage<3;stage++){
        const ne_layer *layer=&ne_layers[stage];int ci=layer->ci,co=layer->co,taps=ci*9;
        float maximum=0;
        for(int i=0;i<ci*h*w;i++){if(!isfinite(a[i]))return -2;float v=fabsf(a[i]);if(v>maximum)maximum=v;}
        float input_scale=maximum>0?maximum/32767.0f:1.0f;
        for(int i=0;i<ci*h*w;i++){long v=lroundf(a[i]/input_scale);if(v>32767)v=32767;if(v< -32767)v=-32767;quantized[i]=(int16_t)v;}
        for(int o=0;o<co;o+=16){
            int lanes=co-o<16?co-o:16;
            for(int r=0;r<h;r++)for(int c=0;c<w;c++){
                int t=0;for(int ic=0;ic<ci;ic++)for(int kr=0;kr<3;kr++)for(int kc=0;kc<3;kc++){
                    int rr=r+kr-1,cc=c+kc-1;
                    window[t++]=(rr<0 || rr>=h || cc<0 || cc>=w)?0:quantized[(ic*h+rr)*w+cc];
                }
                int64_t sums[16];int status=dot(ctx,window,layer->weights+o*taps,taps,lanes,sums,r==0 && c==0);
                if(status)return status;
                for(int l=0;l<lanes;l++){
                    float value=((float)sums[l]*input_scale)*layer->weight_scale[o+l]+layer->bias[o+l];
                    b[((o+l)*h+r)*w+c]=value>0?value:0;
                }
            }
        }
        float squeeze[32],hidden[8],gate[32];int reduction=co/4;
        for(int o=0;o<co;o++){float sum=0;for(int p=0;p<h*w;p++)sum+=b[o*h*w+p];squeeze[o]=sum/(h*w);}
        for(int j=0;j<reduction;j++){
            float sum=layer->se_b1[j];for(int o=0;o<co;o++)sum+=squeeze[o]*layer->se_w1[j*co+o];hidden[j]=sum>0?sum:0;
        }
        for(int o=0;o<co;o++){
            float sum=layer->se_b2[o];for(int j=0;j<reduction;j++)sum+=hidden[j]*layer->se_w2[o*reduction+j];gate[o]=1.0f/(1.0f+expf(-sum));
        }
        if(stage<2){
            for(int o=0;o<co;o++)for(int r=0;r<h/2;r++)for(int c=0;c<w/2;c++){
                float max=0;for(int dr=0;dr<2;dr++)for(int dc=0;dc<2;dc++){float v=b[(o*h+2*r+dr)*w+2*c+dc];if(v>max)max=v;}
                a[(o*(h/2)+r)*(w/2)+c]=max*gate[o];
            }
            h/=2;w/=2;
        }else for(int o=0;o<co;o++)for(int p=0;p<h*w;p++)a[o*h*w+p]=b[o*h*w+p]*gate[o];
    }
    float pooled[32];
    for(int o=0;o<32;o++){float sum=0;for(int p=0;p<48;p++)sum+=a[o*48+p];pooled[o]=sum/48;}
    for(int k=0;k<2;k++){float sum=ne_fc_bias[k];for(int o=0;o<32;o++)sum+=pooled[o]*ne_fc_weights[k*32+o];logits[k]=sum;}
    return 0;
}
void ne_reset(void){
    memset(filter_state,0,sizeof(filter_state));memset(ring,0,sizeof(ring));memset(logs_ring,0,sizeof(logs_ring));
    memset(alarm_history,0,sizeof(alarm_history));received=frames=alarm_count=alarm_pos=0;
}
// C2 uses the same programmable MAC lanes for the 48 real/imaginary kernels.
static int spectral_dots(ne_dot_fn dot, ne_log_frame_fn log_frame, void *ctx) {
    static int16_t kernels[48 * 128];
    static int kernels_ready;
    static int16_t input[18 * 128];
    float scales[18];
    if (!kernels_ready) {
        for (int k = 0; k < 48; ++k)
            for (int n = 0; n < 128; ++n)
                kernels[k * 128 + n] = (int16_t)lroundf(ne_dft[k][n] * 32767.0f);
        kernels_ready = 1;
    }
    for (int c = 0; c < 18; ++c) {
        float maximum = 0;
        for (int n = 0; n < 128; ++n) {
            float value = fabsf(ring[c][n]);
            if (value > maximum) maximum = value;
        }
        scales[c] = maximum > 0 ? maximum / 32767.0f : 1.0f;
        for (int n = 0; n < 128; ++n) {
            long q = lroundf(ring[c][(received - 128 + n) % 128] / scales[c]);
            if (q > 32767) q = 32767;
            if (q < -32767) q = -32767;
            input[c * 128 + n] = (int16_t)q;
        }
    }
    if (log_frame) {
        int32_t logs[18 * 24];
        int status = log_frame(ctx, input, kernels, logs, frames == 0);
        if (status) return status;
        for (int c = 0; c < 18; ++c) {
            // log2((re²+im²) * scale²) = log2(integer power) + 2*log2(scale).
            float correction = 2.0f * log2f(scales[c] / 32767.0f);
            for (int k = 0; k < 24; ++k) {
                int32_t raw = logs[c * 24 + k];
                float log_power = raw == INT32_MIN ? 0 : (float)raw / 4096.0f + correction;
                logs_ring[c][k][frames % 32] =
                    (log_power > 0 ? log_power : 0) - ne_offsets[c];
            }
        }
        return 0;
    }
    // Load each group once and reuse it across all 18 channels of this frame.
    for (int group = 0; group < 48; group += 16) {
        for (int c = 0; c < 18; ++c) {
            int64_t sums[16];
            int status = dot(ctx, input + c * 128, kernels + group * 128, 128, 16, sums, c == 0);
            if (status) return status;
            float scale = scales[c] / 32767.0f;
            for (int k = 0; k < 16; k += 2) {
                float re = (float)sums[k] * scale, im = (float)sums[k + 1] * scale;
                float power = re * re + im * im;
                logs_ring[c][(group + k) / 2][frames % 32] =
                    log2f(power > 1 ? power : 1) - ne_offsets[c];
            }
        }
    }
    return 0;
}

static int push_counts(const int16_t samples[18],float logits[2],float *score,int *alarm,
                       ne_dot_fn dot,ne_dot_fn spectral,ne_log_frame_fn log_frame,void *ctx){
    if(!samples || !logits || !score || !alarm || !dot)return -1;
    for(int c=0;c<18;c++){
        float x=samples[c];
        for(int s=0;s<3;s++){
            float *z=filter_state[c][s];const float *q=ne_sos[s];
            float y=q[0]*x+q[1]*z[0]+q[2]*z[1]-q[4]*z[2]-q[5]*z[3];
            z[1]=z[0];z[0]=x;z[3]=z[2];z[2]=y;x=y;
        }
        ring[c][received%128]=x;
    }
    received++;
    if(received<128 || (received-128)%32)return 0;
    if(spectral || log_frame){
        int status=spectral_dots(spectral,log_frame,ctx);
        if(status)return status;
    }else for(int c=0;c<18;c++)for(int k=0;k<24;k++){
        float re=0,im=0;
        for(int n=0;n<128;n++){float x=ring[c][(received-128+n)%128];re+=x*ne_dft[2*k][n];im+=x*ne_dft[2*k+1][n];}
        float power=re*re+im*im;
        logs_ring[c][k][frames%32]=log2f(power>1?power:1)-ne_offsets[c];
    }
    frames++;
    if(frames<32 || (frames-32)%8)return 0;
    for(int c=0;c<18;c++)for(int k=0;k<24;k++)for(int t=0;t<32;t++){
        float x=logs_ring[c][k][(frames-32+t)%32];long q=lroundf(x/ne_feature_scale);
        if(q>127)q=127;
        if(q< -128)q=-128;
        feature_buffer[(c*24+k)*32+t]=(float)q*(ne_feature_scale/8.0f);
    }
    int status=ne_infer(feature_buffer,logits,dot,ctx);if(status)return status;
    *score=1.0f/(1.0f+expf(logits[0]-logits[1]));
    // Keep the same ten-second scoring start as the research replay.
    if(received<2560){*alarm=0;return 1;}
    alarm_history[alarm_pos]=*score>=ne_threshold;alarm_pos=(alarm_pos+1)%5;
    if(alarm_count<5)alarm_count++;
    int count=0;for(int i=0;i<5;i++)count+=alarm_history[i];*alarm=alarm_count==5 && count>=3;
    return 1;
}

int ne_push_counts(const int16_t samples[18],float logits[2],float *score,int *alarm,ne_dot_fn dot,void *ctx){
    return ne_push_counts_partition(samples,logits,score,alarm,dot,0,ctx);
}

int ne_push_counts_partition(const int16_t samples[18],float logits[2],float *score,int *alarm,
                             ne_dot_fn dot,ne_dot_fn spectral,void *ctx){
    return push_counts(samples,logits,score,alarm,dot,spectral,0,ctx);
}

int ne_push_counts_c3(const int16_t samples[18],float logits[2],float *score,int *alarm,
                      ne_dot_fn dot,ne_log_frame_fn log_frame,void *ctx){
    if(!log_frame)return -1;
    return push_counts(samples,logits,score,alarm,dot,0,log_frame,ctx);
}
