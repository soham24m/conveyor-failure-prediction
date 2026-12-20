# Day 4 saved-data check

| Check | Value |
|---|---:|
| Signal array shape | (600, 10000) (files, samples) |
| Compressed NPZ size | 22,209,335 bytes (21.18 MiB) |
| Sampling rate | 20,000 Hz |
| Seconds per file | 0.5 s |
| Number of files | 600 |
| Fault start file index | 350 |
| Training file indices | 0 through 83 (zero-based, inclusive) |
| Training rows | 84 |
| No training row at or after fault start | True |
| Run 1 seed | 2024 |
| First six-feature alarm file | 501 |

Training membership is the first 84 rows only. File 350 and every later file are excluded. The NPZ stores float32 signal samples and minute offsets. The CSV alarm_flag is true only on the first file of the three-consecutive-score alarm sequence.
