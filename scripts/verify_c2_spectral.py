"""Compare integer spectral arithmetic with C0 on validation EEG."""
import argparse
import ctypes as ct
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
from sklearn.metrics import roc_auc_score

from neuroedge.eeg_demo import ROOT, annotations, labels_at, read_eeg


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--c3", action="store_true", help="compare C3 power/log arithmetic")
    args = parser.parse_args()
    fpga = ROOT / "software/fpga"
    source = ROOT / "data/chbmit/chb01"
    raw = read_eeg(source / "chb01_15.edf") * 4
    counts = np.ascontiguousarray(
        np.clip(np.sign(raw) * np.floor(abs(raw) + 0.5), -32768, 32767).astype(np.int16).T
    )
    labels = annotations((source / "chb01-summary.txt").read_text())["chb01_15"]
    capacity = 4000
    with tempfile.TemporaryDirectory(prefix="ne-c2-") as temp:
        libfile = Path(temp) / "runtime.so"
        subprocess.run(
            ["cc", "-shared", "-fPIC", "-O2", "-ffp-contract=off", str(fpga / "host_replay.c"),
             str(fpga / "neuroedge_runtime.c"), "-lm", "-o", str(libfile)],
            check=True,
        )
        replay = ct.CDLL(str(libfile)).ne_replay_counts_partition
        replay.argtypes = [ct.c_void_p, ct.c_uint, ct.c_void_p, ct.c_void_p,
                           ct.c_void_p, ct.c_uint, ct.c_int]
        captures = []
        for mode in (0, 2 if args.c3 else 1):
            scores = np.zeros(capacity, np.float32)
            alarms = np.zeros(capacity, np.int32)
            ends = np.zeros(capacity, np.uint32)
            n = replay(counts.ctypes.data, len(counts), scores.ctypes.data,
                       alarms.ctypes.data, ends.ctypes.data, capacity, mode)
            if n != 3596:
                raise RuntimeError(f"Expected 3596 decisions, got {n}")
            valid = ends[:n] >= 2560
            captures.append((scores[:n][valid], alarms[:n][valid], ends[:n][valid]))
    c0, offload = captures
    variant = "c3" if args.c3 else "c2"
    np.testing.assert_array_equal(c0[2], offload[2])
    y = labels_at(c0[2], labels)
    base_auc, c2_auc = (float(roc_auc_score(y, capture[0])) for capture in captures)
    result = {
        "source": "native C; software emulation of exact integer MAC sums",
        "record": "chb01_15", "decisions": len(y),
        "c0_auroc": base_auc, f"{variant}_auroc": c2_auc,
        "auroc_drop": base_auc - c2_auc,
        "max_score_difference": float(np.max(np.abs(c0[0] - offload[0]))),
        "alarm_matches": int(np.sum(c0[1] == offload[1])),
        "status": "PASS" if base_auc - c2_auc <= 0.02 else "FAIL",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))
    return int(result["status"] != "PASS")


if __name__ == "__main__":
    raise SystemExit(main())
