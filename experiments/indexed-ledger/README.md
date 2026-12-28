# ExposureLedger: Python interval sweep versus experimental Rust selector

## Decision

Adopt the isolated Python sweep/index candidate after review; retain the Rust selector only as a reproducible experiment. Do not deploy the native dependency by default. No change to the original repository was made.

Pinned baseline: [ExposureLedger-Public @ 79de9fcef113ed01739f1c53c2a910a9b9a39c5f](https://github.com/adrianckc/ExposureLedger-Public/tree/79de9fcef113ed01739f1c53c2a910a9b9a39c5f). All 55 baseline text files used in the original evaluation were retrieved at this exact commit and verified against their Git blob SHA-1 in baseline-manifest.json. Four binary sample assets were excluded from the original evaluation copy; baseline tests passed without them. This branch references the unchanged original files at the repository root, not a duplicate baseline. The source is subject to upstream LICENSE, NOTICE and THIRD_PARTY_NOTICES.md.

## Design

- Python uses sorted start/end events, a bitset of active version ordinals, and a cache of ordinal tuples per distinct mask. Starts are inclusive and ends exclusive; iteration preserves sorted version order and active status even if every rule condition is false.
- Coverage is merged only when adjacent/overlapping and queried with bisect; no coverage gap is filled. Trace grouping/selection, deadline and as_of comparisons, conditions, classification, combination, and all validation/limits are unchanged.
- Native experiment uses one in-process ctypes call on signed UTC microseconds. Rust computes membership for at most 5,000 messages and 160 versions; output is three u64 words per message (max 120,000 bytes for that buffer, not a RAM measurement). No evidence text crosses FFI; candidate rules remain capped at 30,000. The native selector deliberately uses a simple bounded nested interval scan; it is not a full engine rewrite.
- The native candidate requires the local release library. It fails closed if absent or incompatible; there is no implicit download or silent fallback. Use engine_python.py if a native build is unnecessary. Do not place untrusted DLLs in its native/target/release directory.

## Results

Tested on Windows x64, Python 3.14.0, Pydantic 2.12.5, Rust 1.101.0/MSVC. Upstream CI Python 3.12 and Linux not run. Original tests 33/33 and each candidate 33/33 (isolated real directory including CLI subprocesses); Rust 1/1. Differential verification: 266 independent case comparisons across both candidates, 4 fixtures, 250 seeded randomized valid scenarios, 5 bounded workloads, 5 error/overflow cases, 2 explicit boundary cases. Complete result dicts and error type/message matched; explicit assertions for max routes, time boundaries and as_of. No PDF rendering (upstream suite reports PDF checked=False). No real mailbox data used.

Seven alternating warmed end-to-end calls per variant/workload, including validation, native boundary, result assembly, excluding file read and network/HTTP/JSON serialization. Final medians in milliseconds:

| Scenario | Baseline | Python | Native | Python speedup | Native speedup |
|---|---:|---:|---:|---:|---:|
| Upstream finance sample | 0.1509 | 0.1413 | 0.4945 | 1.07x | 0.31x |
| 5000 messages, 160 sparse changes | 39.9763 | 21.3183 | 24.8356 | 1.88x | 1.61x |
| 5000 messages / 160 active rules all false | 240.4554 | 194.9268 | 206.8842 | 1.23x | 1.16x |
| 30000 routes + 20000 traces | 133.8981 | 133.4715 | 147.2197 | 1.00x | 0.91x |
| A single 20000-trace group | 56.5039 | 51.0468 | 55.0798 | 1.11x | 1.03x |

For sparse workloads Python went from roughly 125,074 to 234,540 messages/second (5000/median); this is batch throughput not service QPS. RAM/RSS, cold startup, Linux performance and deployment compatibility were not measured. Native is slower than optimized Python on every measured scenario; trace-group optimization is not warranted by these data.

## Reproduce from branch

Use a Python environment with the exact pinned dependencies in the repository root requirements.txt. Change directory to experiments/indexed-ledger; all commands below use that experiment directory unless otherwise stated. Existing Rust >= 1.85 (edition 2024) and platform toolchain needed only for native experiment. No third-party Rust crates and no installer needed if toolchain already present.

1. Verify pinned file identity with `python verify_baseline.py` (Git blob SHA-1, not plain file SHA-1).
2. From experiment directory: `python generate.py` reconstructs both candidate modules.
3. In native/: `cargo test --offline --release` and `cargo build --offline --release` (Windows MSVC developer shell / target installed; Linux not tested).
4. From root: `python parity.py`; `python upstream.py python`; `python upstream.py native`; `python benchmark.py`.
5. Baseline separately: from repository root: `python -m unittest discover -v`. Benchmark outputs raw timings and medians as benchmark.json.

This experiment directory excludes binaries, build cache, credentials, private paths and personal data. Branch ZIP download contains the original repository files plus the experiment. To apply candidate after review, consider the minimal engine.py diff and selector.py; retain upstream API/tests and default Python. Rollback is reverting those two files. Native experiment is not production ready or recommended by these results.

