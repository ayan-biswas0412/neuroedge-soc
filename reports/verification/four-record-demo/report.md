# Four-record physical demo verification

Each CLI selection loads a distinct 32-second CHB-MIT EEG excerpt beginning
14 seconds before its annotated seizure. The recording ID, annotation,
source and clip checksums, and split are saved with each run. The demo
reuses the previously timing-closed C3 bitstream and ELF.

Tested on Urbana at 100 MHz via JTAG and USB UART on ee217lnx11. All 16
record/mode combinations completed with 28 decisions each (448 decisions).
C1 was bit-exact with C0 per clip. C2 and C3 matched every C0 alarm.
A native C replay independently matched each board alarm and checked
scores within 0.0001. Every steady window used the expected accelerator
cycle count: 0, 209856, 266016 and 297120 for C0 through C3.
Unsupported IDs and tampered clips were rejected before hardware access.

Confusion and accuracy columns apply to all four modes for each clip.
Latencies are board medians in milliseconds with the first decision
excluded. These clips come from one patient; only chb01_26 is held out.

| Recording | Split | TP | TN | FP | FN | Accuracy | C0 ms | C1 ms | C2 ms | C3 ms | C3 vs C0 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| chb01_03 | train | 16 | 11 | 0 | 1 | 96.43% | 1217.8 | 760.3 | 676.2 | 540.6 | 2.25× |
| chb01_04 | train | 17 | 10 | 1 | 0 | 96.43% | 1216.9 | 759.3 | 675.2 | 539.7 | 2.26× |
| chb01_15 | validation | 15 | 11 | 0 | 2 | 92.86% | 1219.8 | 762.0 | 678.2 | 542.4 | 2.25× |
| chb01_26 | test | 15 | 11 | 0 | 2 | 92.86% | 1218.0 | 760.4 | 676.5 | 540.8 | 2.25× |
