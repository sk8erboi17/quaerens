# Optional routed Q4 backend

These patches are the DwarfStar work transferred to the q4 tree. They
target the existing local DS4 dependency at
`dd23541a2df726dae82fbba1cbb4fb233a6e5f02` (MIT, see LICENSE).
The team protocol was adapted from the local DS4 agent fork. All source
extraction, patching, compilation and testing take place inside q4's
ignored build directory. No download or write to the checkout is needed.

- `0001-qwen4-m2.patch` carries the M2 Max BF16 tiles and grouped matrix
  vectors, Q4_K expert shapes, command submission, the host n-gram row
  cache, the native batched team and its tests, and the original measurement
  harness and archived measurements. The original measurements belong to
  the routed checkpoint. The ordinary q4 executable has a different graph.
- `0002-experimental-metallib.patch` preserves the unfinished offline
  shader library experiment separately. The build skips this experiment.
- `0003-q4-comparison.patch` adds `DS4_BENCH_MATCH_Q4=1` to the optional
  driver. It counts the first greedy step for one stream. For multiple
  streams it uses the next prompt ID plus the zero-based worker number
  modulo vocabulary size as the untimed branch token. Use the same input
  file in q4 with one extra prompt token for `--bench-streams`.

Run from the q4 root on the M2 Max. The second command uses the single-file
routed checkpoint. The split UD-Q4_K_M model belongs to `build/q4`.

```sh
make -j4 routed-test
W="$HOME/models/ds4/Qwen4-35B-A3B-Q4_K-Routed-BF16.gguf"
(cd build/qwen4-routed && DS4_BENCH_MATCH_Q4=1 ./speed-bench/qwen4_m2_bench "$W" /absolute/path/to/input.txt 2048 8 24 4 2048 2048)
```

The generated executables and kernels are under `build/qwen4-routed/`.
Use `DS4_QWEN4_M2_REFERENCE=1` there to disable the M2 tuning.
Running `make` or `make DS4_DIR=` does not apply the optional patches
to the q4 executable or to its Mistral backend.
