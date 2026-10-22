#include "sce_dot.hpp"
#include <fstream>
#include <iostream>
int main(int argc, char** argv) {
    std::ifstream input(argc > 1 ? argv[1] : "vectors.txt");
    int cases;
    if (!(input >> cases) || cases < 1) return 1;
    for (int n = 0; n < cases; ++n) {
        int taps, lanes;
        int16_t samples[MAX_TAPS] = {};
        int16_t weights[SCE_LANES][MAX_TAPS] = {};
        int64_t actual[SCE_LANES] = {}, expected[SCE_LANES] = {};
        if (!(input >> taps >> lanes) || taps < 1 || taps > MAX_TAPS ||
            lanes < 1 || lanes > SCE_LANES) return 2;
        for (int t = 0; t < taps; ++t) input >> samples[t];
        for (int l = 0; l < lanes; ++l)
            for (int t = 0; t < taps; ++t) input >> weights[l][t];
        for (int l = 0; l < lanes; ++l) input >> expected[l];
        if (!input || sce_dot(samples, weights, actual, taps, lanes)) return 3;
        for (int l = 0; l < SCE_LANES; ++l)
            if (actual[l] != expected[l]) {
                std::cerr << "Mismatch case " << n << " lane " << l << '\n';
                return 4;
            }
    }
    std::cout << "PASS: " << cases << " Python/C++ tile vectors, P=" << SCE_LANES << '\n';
}
