#ifndef SCE_DRIVER_H
#define SCE_DRIVER_H
#include <stdint.h>
#include <stddef.h>
typedef uint32_t (*sce_read_fn)(void *,uint32_t);
typedef void (*sce_write_fn)(void *,uint32_t,uint32_t);
typedef struct {void *io; sce_read_fn read; sce_write_fn write; uint32_t timeout_polls; uint64_t last_transfer_cycles,last_compute_cycles,last_readback_cycles;} sce_device;
int sce_init(sce_device *dev);
uint64_t sce_ticks(sce_device *dev);
int sce_dot_hw(void *context,const int16_t *x,const int16_t *weights,int taps,int lanes,int64_t *result,int load_weights);
int sce_log_frame_hw(void *,const int16_t *,const int16_t *,int32_t *,int);
#endif
