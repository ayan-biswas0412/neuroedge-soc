"""Convert an EDF excerpt to the frozen replay format."""
import argparse
import hashlib
import json
from pathlib import Path

from edf_input import extract_clip


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('edf')
    parser.add_argument('--channels', type=Path, help='JSON file with 18 labels or zero-based indices in model order')
    parser.add_argument('--start', type=float, default=0)
    parser.add_argument('--output', type=Path, default=Path('clip.bin'))
    parser.add_argument('--list-channels', action='store_true')
    args = parser.parse_args()
    if args.list_channels:
        try:
            import pyedflib
        except ImportError:
            parser.error('Install pyedflib to inspect EDF channels.')
        with pyedflib.EdfReader(args.edf) as recording:
            for i, label in enumerate(recording.getSignalLabels()):
                print(i, label.strip(), recording.getSampleFrequency(i), recording.getPhysicalDimension(i))
        return
    if args.channels is None:
        parser.error('Supply the trained-model channel order via --channels.')
    try:
        raw = extract_clip(args.edf, json.loads(args.channels.read_text()), args.start)
    except ValueError as exc:
        parser.error(str(exc))
    args.output.write_bytes(raw)
    print(f'{len(raw)} bytes · SHA-256 {hashlib.sha256(raw).hexdigest()}')


if __name__ == '__main__':
    main()
