"""Offline design only; deployment reads frozen Q30 coefficients."""
import json
from pathlib import Path
import numpy as np
import scipy
from scipy import signal


def main():
    # N=2 bandpass produces FOUR poles (two SOS), explicitly total order four.
    band = signal.butter(2, [1, 50], btype='bandpass', fs=256, output='sos')
    b, a = signal.iirnotch(60, 30, fs=256)
    sos = np.vstack([band, signal.tf2sos(b, a)])
    quantized = np.rint(sos * 2**30).astype(np.int64)
    result = dict(version='v0.2.0', sample_rate_hz=256, bandpass_hz=[1,50],
                  bandpass_total_order=4, notch_hz=60, notch_q=30,
                  coefficient_fraction_bits=30, state_fraction_bits=12,
                  microvolts_per_count=0.25, startup='zero, continuous causal state',
                  designer_scipy=scipy.__version__, sos_float=sos.tolist(),
                  sos_q30=quantized.tolist())
    Path('configs/filter-v0.2.0.json').write_text(json.dumps(result, indent=2)+'\n')

if __name__ == '__main__':
    main()
