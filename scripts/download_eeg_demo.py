"""Download only the four declared public recordings; validate known file hashes."""
import urllib.request
from pathlib import Path
import json
from neuroedge.eeg_demo import ROOT,SPLITS,sha256


def main():
    destination=ROOT/'data/chbmit/chb01';destination.mkdir(parents=True,exist_ok=True)
    results=ROOT/'artifacts/eeg_demo/results.json'
    known=json.loads(results.read_text()) if results.exists() else {}
    names=['chb01-summary.txt']+[r+'.edf' for values in SPLITS.values() for r in values]
    for name in names:
        path=destination/name
        expected=known.get('summary_sha256') if name.endswith('.txt') else known.get('records',{}).get(name[:-4],{}).get('sha256')
        if not path.exists():
            temporary=path.with_suffix(path.suffix+'.partial')
            print('Downloading',name,flush=True)
            urllib.request.urlretrieve('https://physionet.org/files/chbmit/1.0.0/chb01/'+name,temporary)
            if expected and sha256(temporary)!=expected:raise ValueError('download checksum mismatch: '+name)
            temporary.replace(path)
        if expected and sha256(path)!=expected:raise ValueError('checksum mismatch: '+name)
        print('Verified',name,flush=True)

if __name__=='__main__':main()
