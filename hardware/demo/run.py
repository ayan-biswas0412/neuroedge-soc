"""Run and validate the NeuroEdge demonstration over the board's USB UART."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import select
import shutil
import socket
import statistics
import subprocess
import termios
import time
import tty
from datetime import datetime

BASE = "/package/eda/xilinx"


def open_uart(device):
    fd = os.open(device, os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK)
    try:
        tty.setraw(fd)
        attr = termios.tcgetattr(fd)
        attr[2] &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB | termios.CRTSCTS)
        attr[2] |= termios.CS8 | termios.CLOCAL | termios.CREAD
        attr[4] = attr[5] = termios.B115200
        termios.tcsetattr(fd, termios.TCSANOW, attr)
        termios.tcflush(fd, termios.TCIFLUSH)
        return fd
    except BaseException:
        os.close(fd)
        raise


def hardware_server_ready():
    try:
        with socket.create_connection(("127.0.0.1", 3121), timeout=0.5):
            return True
    except OSError:
        return False


def decision_end_seconds(clip, index):
    return clip["start_seconds"] + (
        clip["first_decision_samples"] + index * clip["decision_hop_samples"]
    ) / clip["sample_rate_hz"]


def alarm_confusion(clip, alarms):
    """Apply the project labeling rule to the newest one-second interval."""
    counts = dict(tp=0, tn=0, fp=0, fn=0)
    for index, alarm in enumerate(alarms):
        end = decision_end_seconds(clip, index)
        overlap = sum(
            max(0, min(end, stop) - max(end - 1, start))
            for start, stop in clip["seizure_intervals_seconds"]
        )
        positive = overlap >= 0.5
        counts[("t" if positive == bool(alarm) else "f") + ("p" if alarm else "n")] += 1
    return {**counts, "accuracy": (counts["tp"] + counts["tn"]) / len(alarms)}


def summarize(text, clip):
    expected = clip["expected_decisions_per_mode"]
    modes = tuple(clip.get("modes", ("C0", "C1")))
    lines = text.splitlines()
    timing = list(csv.DictReader(
        line for line in lines if line.startswith(("config,", *(mode + "," for mode in modes)))
    ))
    metrics = {}
    for mode in modes:
        rows = [row for row in timing if row["config"] == mode]
        if [int(row["decision"]) for row in rows] != list(range(expected)):
            raise ValueError(f"Incomplete {mode} timing data")
        for row in rows:
            parts = ("transfer_cycles", "mac_cycles", "readback_cycles", "other_cycles")
            if (row["match"] not in (("0", "1") if mode in ("C2", "C3") else ("1",)) or row["source"] != "board"
                    or int(row["clock_hz"]) != 100_000_000
                    or sum(int(row[key]) for key in parts) != int(row["total_cycles"])):
                raise ValueError(f"Invalid {mode} timing row: {row}")
        steady = rows[1:]
        scores = [
            re.fullmatch(rf"EEG,{mode},(\d+),score_ppm=(\d+),alarm=([01])", line)
            for line in lines if line.startswith(f"EEG,{mode},")
        ]
        if any(match is None for match in scores) or [
            int(match[1]) for match in scores
        ] != list(range(expected)):
            raise ValueError(f"Incomplete {mode} detector output")
        metrics[mode] = {
            "decisions": len(rows),
            "alarm_matches_c0": sum(row["match"] == "1" for row in rows),
            "median_ms_excluding_first": statistics.median(
                int(row["total_cycles"]) / 100_000 for row in steady
            ),
            **{
                "median_" + key.replace("_cycles", "_ms").replace("mac_", "accelerator_"):
                    statistics.median(int(row[key]) / 100_000 for row in steady)
                for key in ("transfer_cycles", "mac_cycles", "readback_cycles", "other_cycles")
            },
            "alarm_decisions": [int(match[1]) for match in scores if match[3] == "1"],
            "alarm_confusion": alarm_confusion(clip, [int(match[3]) for match in scores]),
            "scores_and_alarms": [(int(match[2]), int(match[3])) for match in scores],
        }
        if mode != "C3":
            metrics[mode]["median_mac_ms"] = metrics[mode]["median_accelerator_ms"]
    if metrics["C0"]["scores_and_alarms"] != metrics["C1"]["scores_and_alarms"]:
        raise ValueError("C0/C1 serial detector output differs")
    for mode in metrics:
        metrics[mode].pop("scores_and_alarms")
    for mode, predecessor in zip(modes[2:], modes[1:]):
        for reference in ("C0", predecessor):
            metrics[f"{mode.lower()}_speedup_vs_{reference.lower()}"] = (
                metrics[reference]["median_ms_excluding_first"] /
                metrics[mode]["median_ms_excluding_first"]
            )
    metrics["median_speedup"] = (
        metrics["C0"]["median_ms_excluding_first"] / metrics["C1"]["median_ms_excluding_first"]
    )
    return metrics


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    root = Path(__file__).resolve().parent
    records = sorted(p.parent.name for p in (root / "records").glob("*/clip.json"))
    parser.add_argument("--record", choices=records or None,
                        help="EEG recording ID (default chb01_26 in a four-record bundle)")
    parser.add_argument("--list-records", action="store_true",
                        help="List the recordings and their training roles")
    parser.add_argument("--uart", default="/dev/ttyUSB1")
    parser.add_argument("--listen-only", action="store_true",
                        help="Capture UART while you launch from Vitis Unified")
    args = parser.parse_args()
    if args.list_records:
        for record in records:
            info = json.loads((root / "records" / record / "clip.json").read_text())
            print(f"{record}  {info['split']}  clip starts at {info['start_seconds']} s")
        if not records:
            print("Single-record bundle; see clip.json")
        return
    if args.record and not records:
        parser.error("This single-record bundle has no selectable recordings")
    selected = (args.record or "chb01_26") if records else None
    if selected is not None and selected not in records:
        parser.error("Specify --record from the list shown by --list-records")
    clip_dir = root / "records" / selected if selected else root
    clip = json.loads((clip_dir / "clip.json").read_text())
    replay = clip_dir / "demo-replay.bin"
    payload = replay.read_bytes()
    if selected and (clip["record"] != selected or clip["samples_per_channel"] != 8192
                     or len(payload) != 8192 * 18 * 2 or clip["modes"] != ["C0", "C1", "C2", "C3"]):
        raise ValueError(f"Incompatible four-mode replay metadata for {selected}")
    if hashlib.sha256(payload).hexdigest() != clip["sha256"]:
        raise ValueError("Replay clip checksum mismatch")
    if shutil.which("fuser") and subprocess.run(
        ["fuser", args.uart], capture_output=True
    ).returncode == 0:
        raise SystemExit(f"Close the existing serial terminal on {args.uart} before running")
    expected = clip["expected_decisions_per_mode"]
    modes = tuple(clip.get("modes", ("C0", "C1")))
    prefix = f"{selected}-" if selected else ""
    out = root / "runs" / (prefix + datetime.now().strftime("%Y%m%d-%H%M%S-%f"))
    out.mkdir(parents=True)
    (out / "clip.json").write_text(json.dumps(clip, indent=2) + "\n")
    print(f"Recording {clip['record']} | clip starts at {clip['start_seconds']} s"
          + (f" | model split: {clip['split']}" if "split" in clip else ""), flush=True)
    if args.listen_only:
        print(f"Load {replay} at 0x81000000 before resuming in Vitis.", flush=True)
    fd = open_uart(args.uart)
    server = launcher = None
    print(f"Capturing {args.uart} at 115200 baud. Logs: {out}", flush=True)
    try:
        with (out / "xsdb.log").open("wb") as xslog, (out / "uart.log").open("wb", buffering=0) as raw:
            if not args.listen_only:
                if not hardware_server_ready():
                    with (out / "hw_server.log").open("wb") as serverlog:
                        server = subprocess.Popen(
                            [f"{BASE}/Vivado/2023.2/bin/hw_server", "-s", "tcp:127.0.0.1:3121"],
                            stdout=serverlog, stderr=subprocess.STDOUT,
                        )
                    for _ in range(20):
                        if hardware_server_ready():
                            break
                        if server.poll() is not None:
                            raise RuntimeError("Hardware server exited; see hw_server.log")
                        time.sleep(0.25)
                    else:
                        raise RuntimeError("Hardware server did not open port 3121")
                launcher = subprocess.Popen(
                    [f"{BASE}/Vitis/2023.2/bin/xsdb", str(root / "launch.tcl"), str(root), str(replay)],
                    stdout=xslog, stderr=subprocess.STDOUT,
                )
            seen, stream, pending = set(), [], b""
            deadline = time.monotonic() + (360 if "C3" in modes else 240)
            while time.monotonic() < deadline and seen != set(modes):
                if launcher is not None and launcher.poll() not in (None, 0):
                    raise RuntimeError("FPGA/application launch failed; see xsdb.log")
                if not select.select([fd], [], [], 1)[0]:
                    continue
                chunk = os.read(fd, 4096)
                raw.write(chunk)
                pending += chunk
                while b"\n" in pending:
                    line, pending = pending.split(b"\n", 1)
                    text = line.rstrip(b"\r").decode("ascii", errors="replace")
                    stream.append(text)
                    if text.startswith("ERROR,"):
                        raise RuntimeError(text)
                    passed = re.fullmatch(rf"PASS,(C[0-3]),{expected} (?:bit-exact|quantized spectral|resident spectral power/log) replay decisions", text)
                    if passed and passed[1] in modes:
                        seen.add(passed[1])
                        print(text, flush=True)
                    elif text.startswith("NEUROEDGE"):
                        print(text, flush=True)
                    else:
                        score = re.fullmatch(r"EEG,(C[0-3]),(\d+),score_ppm=(\d+),alarm=([01])", text)
                        if score:
                            mode, decision, ppm, alarm = score.groups()
                            t = decision_end_seconds(clip, int(decision))
                            minutes, seconds = divmod(t, 60)
                            print(f"{mode} | recording {int(minutes):02d}:{seconds:06.3f} | "
                                  f"score {int(ppm) / 10000:6.2f}% | "
                                  f"{'ALARM' if alarm == '1' else 'no alarm'}", flush=True)
            if seen != set(modes):
                raise TimeoutError(f"Incomplete USB UART replay; see {out}")
            metrics = summarize("\n".join(stream), clip)
            metrics["record"] = clip["record"]
            metrics["clip_start_seconds"] = clip["start_seconds"]
            (out / "results.json").write_text(json.dumps(metrics, indent=2) + "\n")
            print("\nAlarm accuracy on this demo clip (all decisions)")
            for mode in modes:
                data = metrics[mode]
                alarm = data["alarm_confusion"]
                correct = alarm["tp"] + alarm["tn"]
                print(f"{mode}  TP={alarm['tp']}  TN={alarm['tn']}  FP={alarm['fp']}  "
                      f"FN={alarm['fn']}  accuracy={alarm['accuracy']:.2%} "
                      f"({correct}/{data['decisions']})")
                print(f"{mode} median {data['median_ms_excluding_first']:.1f} ms "
                      f"({data['decisions']} decisions, first excluded from median)")
            print(f"C1 speedup vs C0: {metrics['median_speedup']:.2f}x")
            for mode, predecessor in zip(modes[2:], modes[1:]):
                key = mode.lower()
                print(f"{mode} speedup vs C0: {metrics[f'{key}_speedup_vs_c0']:.2f}x")
                print(f"{mode} speedup vs {predecessor}: "
                      f"{metrics[f'{key}_speedup_vs_{predecessor.lower()}']:.2f}x")
                matches = metrics[mode]["alarm_matches_c0"]
                print(f"{mode} alarm agreement with C0: {matches}/{expected}")
    finally:
        os.close(fd)
        for proc in (launcher, server):
            if proc is not None and proc.poll() is None:
                proc.terminate()
                proc.wait(timeout=10)


if __name__ == "__main__":
    main()
