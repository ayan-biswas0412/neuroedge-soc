"""Prepare a board input binary from held-out physical EEG; no inference/retuning."""
import json
from pathlib import Path
import numpy as np
from neuroedge.eeg_demo import ROOT,read_eeg,sha256


def main():
    source=ROOT/'data/chbmit/chb01/chb01_26.edf'
    provenance=json.loads((ROOT/'artifacts/eeg_demo/results.json').read_text())
    assert sha256(source)==provenance['records']['chb01_26']['sha256']
    raw=read_eeg(source)*4
    counts=np.clip(np.sign(raw)*np.floor(abs(raw)+.5),-32768,32767).astype('<i2')
    out=ROOT/'build/fpga-c1';out.mkdir(parents=True,exist_ok=True)
    counts.T.copy().tofile(out/'replay.bin')
    (ROOT/'software/fpga/generated/replay_config.h').write_text('// Generated; time-major, 18 little-endian INT16 channels.\n#define NE_INPUT_SAMPLES '+str(counts.shape[1])+'u\n')
    (out/'replay.json').write_text(json.dumps({'samples_per_channel':counts.shape[1],'channels':18,
        'input_base':'0x81000000','bytes':int(counts.nbytes),'sha256':sha256(out/'replay.bin'),'source_sha256':sha256(source)},indent=2)+'\n')
    print('Prepared',counts.shape[1],'samples/channel; binary bytes',counts.nbytes)

if __name__=='__main__':main()
