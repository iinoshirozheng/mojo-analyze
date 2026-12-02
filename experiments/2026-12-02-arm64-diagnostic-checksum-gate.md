# 2026-12-02 — ARM64 scanner CPU-time diagnostic: empty checksum gate

## Question
Can the research-only CPU-time runner publish apparently consistent results when all three subprocess variants emit an empty checksum? The canonical benchmark already rejects empty checksums; this is a separate diagnostic path used by the outstanding checked-Span ARM64 investigation.

## Evidence and method
Pinned pre-change main: 55e7f6071bbd821e10e87e255ab6b455e0da48c1. Original runner Git blob c9bbb336ffa476cda2621b472da0eeba8c0afbc4 (local git hash-object verified). Linux x86_64, Python 3.13.5, actual taskset affinity 0–4; Mojo and Pixi unavailable. No real scanner timing inferred. The fixture is a real executable subprocess used for both Mojo and C paths; it emits a synthetic TIME_SECONDS 0.25 and a controlled checksum. Three variants, preflight, one warmup, two measured trials per variant. Existing output seeded with sentinel bytes. Test valid 42, valid 0, empty string, whitespace-only. Run against original and patched runner.

## Result
| Fixture | Original | Patched |
|---|---|---|
| 42 | Published | Published |
| 0 | Published | Published |
| Empty | Published (incorrect) | Rejected; prior output unchanged |
| Whitespace-only | Published (incorrect) | Rejected; prior output unchanged |

All eight expected end-to-end outcomes asserted; accepted outputs also checked for three variants, exact checksum and both synthetic elapsed samples. Both scripts pass py_compile. A checksum value of the string "0" remains valid. This is not proof of real Mojo output correctness.

## Change
Reject empty stripped checksum in run() before returning a sample. Scope is the research runner only: no canonical benchmark/results/chart changes and no historical data invalidation without evidence. Locally tested patched runner Git blob 27f6c77bb977cfe299fb38baf1f67f2f81b0711f. Other protocol differences were not evaluated by this experiment. Native ARM64 measurements remain pending; no new performance inference.

## Reproduction
From repository root (Linux with taskset):
```sh
git show 55e7f6071bbd821e10e87e255ab6b455e0da48c1:experiments/csvagg_scan_access/run_cpu_time_bench.py > /tmp/old-cputime.py
python experiments/csvagg_scan_access/test_cpu_time_checksum_gate.py /tmp/old-cputime.py original
python experiments/csvagg_scan_access/test_cpu_time_checksum_gate.py experiments/csvagg_scan_access/run_cpu_time_bench.py fixed
```
