"""Build a short, UART-based demo from an existing Vitis Unified build."""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import shutil
import subprocess

START_SECONDS = 1848
SAMPLE_RATE = 256
SAMPLES = 8192
FRAME_BYTES = 18 * 2
SOURCE_REPLAY_SHA256 = "6ea06c4eb704201c732e187281812c1831140e958b934719775597e0806b4b5e"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("build_root", type=Path, help="original build/fpga-c1")
    parser.add_argument("output", type=Path, help="new demo directory")
    parser.add_argument("--c2", action="store_true", help="also offload spectral dot products")
    args = parser.parse_args()
    root = args.build_root.resolve()
    out = args.output.resolve()
    out.mkdir()
    recording = (root / "replay.bin").read_bytes()
    if hashlib.sha256(recording).hexdigest() != SOURCE_REPLAY_SHA256:
        raise ValueError("Expected the frozen chb01_26 replay input")
    start = START_SECONDS * SAMPLE_RATE * FRAME_BYTES
    clip = recording[start : start + SAMPLES * FRAME_BYTES]
    if len(clip) != SAMPLES * FRAME_BYTES:
        raise ValueError("Short replay input")
    (out / "demo-replay.bin").write_bytes(clip)
    (out / "clip.json").write_text(json.dumps({
        "record": "chb01_26",
        "start_seconds": START_SECONDS,
        "sample_rate_hz": SAMPLE_RATE,
        "samples_per_channel": SAMPLES,
        "expected_decisions_per_mode": 28,
        "modes": ["C0", "C1", "C2"] if args.c2 else ["C0", "C1"],
        "first_decision_samples": 1120,
        "decision_hop_samples": 256,
        "seizure_intervals_seconds": [[1862, 1963]],
        "sha256": hashlib.sha256(clip).hexdigest(),
    }, indent=2) + "\n")

    app = root / "vitis-unified/eeg_replay"
    build = app / "build"
    sources = Path(__file__).resolve().parents[2] / "software/fpga" if args.c2 else app / "src"
    original = (sources / "board_main.c").read_text()
    include = '#include "generated/replay_config.h"'
    timer_filter = "if(decision>=50 && decision<250)"
    if original.count(include) != 1 or original.count(timer_filter) != 1:
        raise ValueError("Unexpected version of the board replay source")
    demo_source = original.replace(
        include, f"{include}\n#undef NE_INPUT_SAMPLES\n#define NE_INPUT_SAMPLES {SAMPLES}u"
    ).replace(timer_filter, "if(decision>=0)")
    demo_source = demo_source.replace(
        'int main(void){',
        'int main(void){\n    puts("NEUROEDGE DEMO | prerecorded EEG | compare C0 and C1");',
    )
    source = out / "demo_main.c"
    source.write_text(demo_source)
    if args.c2:
        source.write_text("#define NE_MODE_COUNT 3\n" + demo_source.replace("compare C0 and C1","compare C0, C1 and C2"))
    cmd = shlex.split((build / "CMakeFiles/eeg_replay.elf.dir/link.txt").read_text())
    obj = out / "demo_main.o"
    compile_flags = cmd[:cmd.index("-Wl,--no-relax")]
    subprocess.run(
        [*compile_flags, "-I", str(sources), "-c", str(source), "-o", str(obj)],
        cwd=build, check=True,
    )
    index = next(i for i, word in enumerate(cmd) if Path(word).name == "board_main.c.obj")
    cmd[index] = str(obj)
    if args.c2:
        runtime = out / "neuroedge_runtime.o"
        subprocess.run(
            [*compile_flags, "-I", str(sources), "-c",
             str(sources / "neuroedge_runtime.c"), "-o", str(runtime)],
            cwd=build, check=True,
        )
        index = next(i for i, word in enumerate(cmd)
                     if Path(word).name == "neuroedge_runtime.c.obj")
        cmd[index] = str(runtime)
    cmd[cmd.index("-o") + 1] = str(out / "demo.elf")
    subprocess.run(cmd, cwd=build, check=True)
    for name in ("run.py", "launch.tcl"):
        shutil.copy2(Path(__file__).with_name(name), out / name)


if __name__ == "__main__":
    main()
