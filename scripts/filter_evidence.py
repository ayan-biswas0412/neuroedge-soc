"""Reproducible filter measurements and portable integer stream vectors."""
import json
from pathlib import Path
import numpy as np
from scipy import signal
from neuroedge.filtering import FixedSOS, load_coefficients


def evidence(out):
    config = json.loads(Path('configs/filter-v0.2.0.json').read_text())
    rng = np.random.default_rng(695002)
    t = np.arange(8192)/256
    inputs = {'impulse': np.r_[20000, np.zeros(8191)], 'dc': np.full(8192,10000),
              'tone_10_60': np.rint(5000*np.sin(2*np.pi*10*t)+2000*np.sin(2*np.pi*60*t)),
              'random': rng.integers(-10000,10001,8192)}
    measurements = {}
    for name, x in inputs.items():
        dut = FixedSOS()
        y = np.array(dut.push(x.astype(int)))
        error = y - signal.sosfilt(config['sos_float'], x)
        measurements[name] = {'samples':len(x), 'max_error_counts':float(max(abs(error))),
                              'rms_error_counts':float(np.sqrt(np.mean(error**2))),
                              'state_saturations':dut.state_saturations,
                              'output_saturations':dut.output_saturations}
        assert max(abs(error)) < 1, name
    x = rng.integers(-30000,30001,1024).tolist()
    dut = FixedSOS()
    vectors = {'version':'v0.2.0', 'input':x, 'output':dut.push(x),
               'final_states':dut.states, 'sos_q30':load_coefficients()}
    (out/'vectors.json').write_text(json.dumps(vectors, separators=(',',':'))+'\n')
    return measurements
