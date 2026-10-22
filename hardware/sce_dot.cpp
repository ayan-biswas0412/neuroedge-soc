#include "sce_dot.hpp"
int sce_dot(const int16_t samples[MAX_TAPS],
            const int16_t weights[SCE_LANES][MAX_TAPS],
            int64_t result[SCE_LANES], int taps, int active_lanes) {
#ifdef __SYNTHESIS__
#pragma HLS ARRAY_PARTITION variable=weights complete dim=1
#pragma HLS ARRAY_PARTITION variable=result complete dim=1
#endif
    for (int lane = 0; lane < SCE_LANES; ++lane) result[lane] = 0;
    if (taps < 1 || taps > MAX_TAPS || active_lanes < 1 || active_lanes > SCE_LANES)
        return -1;
    for (int t = 0; t < taps; ++t) {
#ifdef __SYNTHESIS__
#pragma HLS PIPELINE II=1
#endif
        const int16_t x = samples[t];
        for (int lane = 0; lane < SCE_LANES; ++lane) {
#ifdef __SYNTHESIS__
#pragma HLS UNROLL
#endif
            if (lane < active_lanes)
                result[lane] += static_cast<int64_t>(x) * weights[lane][t];
        }
    }
    return 0;
}
