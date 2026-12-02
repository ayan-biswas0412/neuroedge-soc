"""Prepare four 32-second C0-C3 clips from the frozen CHB-MIT recordings."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from neuroedge.eeg_demo import ROOT, read_eeg, sha256


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--output", type=Path, required=True, help="demo directory")
    ap.add_argument("--edf-dir", type=Path, default=ROOT / "data/chbmit/chb01")
    args = ap.parse_args()
    provenance = json.loads((ROOT / "artifacts/eeg_demo/results.json").read_text())
    rate, samples = 256, 8192
    for split, records in provenance["splits"].items():
        for record in records:
            info = provenance["records"][record]
            source = args.edf_dir / f"{record}.edf"
            if sha256(source) != info["sha256"]:
                raise ValueError(f"Unexpected EDF checksum for {record}")
            events = info["events_seconds"]
            start = max(0, int(events[0][0]) - 14)
            raw = read_eeg(source)[:, start * rate:start * rate + samples] * 4
            if raw.shape != (18, samples) or not np.isfinite(raw).all():
                raise ValueError(f"Incomplete or invalid clip for {record}")
            counts = np.clip(np.sign(raw) * np.floor(abs(raw) + 0.5), -32768, 32767)
            payload = counts.T.astype("<i2").tobytes()
            out = args.output / "records" / record
            out.mkdir(parents=True, exist_ok=True)
            (out / "demo-replay.bin").write_bytes(payload)
            clip = {
                "record": record, "split": split, "source_sha256": info["sha256"],
                "start_seconds": start, "sample_rate_hz": rate,
                "samples_per_channel": samples, "expected_decisions_per_mode": 28,
                "first_decision_samples": 1120, "decision_hop_samples": 256,
                "modes": ["C0", "C1", "C2", "C3"], "seizure_intervals_seconds": events,
                "sha256": hashlib.sha256(payload).hexdigest(),
            }
            (out / "clip.json").write_text(json.dumps(clip, indent=2) + "\n")
            print(record, split, f"{start}–{start + 32} s", clip["sha256"])


if __name__ == "__main__":
    main()
