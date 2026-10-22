#pragma once
#include <cstdint>
#ifndef SCE_LANES
#define SCE_LANES 16
#endif
static_assert(SCE_LANES == 4 || SCE_LANES == 8 || SCE_LANES == 16 || SCE_LANES == 32,
              "supported lanes: 4, 8, 16, 32");
constexpr int MAX_TAPS = 288;
// Prototype compute tile only: no AXI, post-ops, address generator or residency.
// Caller sign-extends INT8 for CNN; spectral operands use all 16 bits.
int sce_dot(const int16_t samples[MAX_TAPS],
            const int16_t weights[SCE_LANES][MAX_TAPS],
            int64_t result[SCE_LANES], int taps, int active_lanes);
