#define SCE_DRIVER_TEST_NO_MAIN
#include "test_driver.c"
#include "neuroedge_runtime.h"
#include "generated/smoke_features.h"
#include <math.h>
int main(void){
    float sw[2],hw[2];sce_device d={&m,read_reg,write_reg,32,0,0,0};assert(sce_init(&d)==0);
    assert(ne_infer(smoke_features,sw,ne_dot_sw,0)==0);
    assert(ne_infer(smoke_features,hw,sce_dot_hw,&d)==0);
    assert(!memcmp(sw,hw,sizeof(sw)));
    for(int i=0;i<2;i++)assert(fabsf(sw[i]-smoke_expected[i])<.001f);
    int16_t zeros[18]={0};int count=0,alarm;float score;
    ne_reset();
    for(int i=0;i<1376;i++){
        int rc=ne_push_counts(zeros,sw,&score,&alarm,ne_dot_sw,0);assert(rc>=0);
        if(rc){assert(i+1==1120 || i+1==1376);count++;assert(!alarm);}
    }
    assert(count==2);
    puts("PASS: complete CNN C0 vs mocked-MMIO C1 bit-exact, trained trace tolerance, streaming warmup");return 0;
}
