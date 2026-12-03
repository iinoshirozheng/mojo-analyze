# 2026-12-03 — ARM64 diagnostic finite-positive wall-time gate

## Question
Can the research-only CPU-time scanner diagnostic publish a nonpositive or nonfinite TIME_SECONDS despite matching checksums? The canonical harness has had a separate finite-positive gate since Nov 6; the diagnostic path is independent. This extends Dec 2's checksum fix to a different input invariant, without altering canonical benchmark measurements.

## Method
Starting main after radar: 0c01f1612601675a6aa98373b67850ca4dc22034. Retrieved original runner, reproduced it locally, and confirmed git hash-object matched the source blob 27f6c77bb977cfe299fb38baf1f67f2f81b0711f. Linux x86_64, Python 3.13.5, taskset affinity 0–4; no Mojo/Pixi. A real executable subprocess for each of three variants emits controlled synthetic wall-time and constant checksum 42. One warmup and two measured trials requested per variant, with a sentinel existing output file. Nine fixtures against each of original and fixed runner; valid outputs checked for checksum, variant count and both reported wall samples. No actual performance samples.

## Observed results
| TIME_SECONDS | Original | Fixed |
|---|---|---|
| 0.25, 1e-9 | published | published |
| -0.25 | incorrectly published | rejected at input |
| 0, -0.0 | rejected downstream | rejected at input |
| NaN, Infinity, -Infinity, 1e309 | rejected downstream in this two-trial fixture | rejected at input |

All fixed invalid cases exited nonzero with contextual invalid TIME_SECONDS and left prior output bytes intact. Original invalid cases that failed also retained prior bytes. Original baseline fixture logs observed negative publication; baseline test deliberately allows invalid values to fail elsewhere and reports their outcomes (does not assert a particular pre-fix failure mode). Both runner versions and regression script passed py_compile. Local patched runner Git blob e4a7d3c3aa5da01f68de4cd88a1db979e28914d0; regression script blob 4b2454a0d4ff8f350456140c07436b05300f24ed.

## Intervention and conclusion
Add math.isfinite and strict positivity check in run() before returning a sample. Matching checksums do not ensure a valid timing sample. Reject at ingestion rather than relying on statistics/division to happen to reject bad samples. This is the same established correctness principle as Nov 6, verified on the independent diagnostic path. No codegen claim; no change to historical data, canonical harness, charts, or ANALYSIS.md. Full timing grammar, duplicate markers, crash-atomic publication and CPU/clock scope are outside this one experiment. Native ARM64 matched-region clock diagnosis remains unresolved; remote CI not verified.

## Reproduce (Linux, taskset)
```sh
git show 0c01f1612601675a6aa98373b67850ca4dc22034:experiments/csvagg_scan_access/run_cpu_time_bench.py > /tmp/old-cputime.py
python experiments/csvagg_scan_access/test_cpu_time_timing_gate.py /tmp/old-cputime.py original
python experiments/csvagg_scan_access/test_cpu_time_timing_gate.py experiments/csvagg_scan_access/run_cpu_time_bench.py fixed
```
