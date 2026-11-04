"""Fetch the board vendor's original DDR design, pinned by inspected SHA-256."""
import hashlib
import urllib.request
from pathlib import Path
URL='https://www.realdigital.org/downloads/45eb12d2b629dc443b954667cae7b9b3.txt'
EXPECTED='ea1e1ac359cfb82bc1d17f1e6c00b26c16204b0716886fcb5e720f2dbd3c8dc8'


def main():
    target=Path('build/fpga-c1/vendor/UrbanaDDRtest.tcl');target.parent.mkdir(parents=True,exist_ok=True)
    data=target.read_bytes() if target.exists() else urllib.request.urlopen(URL,timeout=30).read()
    if hashlib.sha256(data).hexdigest()!=EXPECTED:raise ValueError('Vendor source changed; review it before updating the pin')
    target.write_bytes(data);print('Verified vendor DDR reference')

if __name__=='__main__':main()
