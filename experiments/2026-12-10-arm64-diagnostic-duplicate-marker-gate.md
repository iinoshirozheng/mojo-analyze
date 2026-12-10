# 2026-12-10 — Reject duplicate scanner diagnostic protocol markers

## Research question
Can the research-only CPU-time harness accept multiple timing or checksum markers in one subprocess, even with the Dec 2 empty-checksum and Dec 3 finite-positive fixes? This is a distinct cardinality invariant; not a native performance experiment. Canonical ARM64 checked-Span region CPU/wall diagnosis remains priority, but local Linux x86_64 has no Mojo or Pixi.

## Method
Main after radar: a624775c747895247368aceb98ec23c1522d430e. Original runner copied from connector, git hash-object verified e4a7d3c3aa5da01f68de4cd88a1db979e28914d0. Python 3.13.5, x86_64 Linux, allowed CPUs 0–4, actual taskset/subprocess. Seven fixtures each run against original and patched runner, using all three variants, one warmup and two measured synthetic trials. Seed existing result with sentinel bytes. For accepted fixtures verify exact checksum, all three variants and both synthetic 0.25 wall samples; for rejected duplicates verify contextual error and unchanged output bytes.

| Fixture | Original | Patched |
|---|---|---|
| single timing/checksum | published | published |
| checksum 0 | published | published |
| duplicate identical timing | published incorrectly | rejected |
| duplicate conflicting timing | published incorrectly | rejected |
| duplicate identical checksum | published incorrectly | rejected |
| duplicate conflicting checksum | published incorrectly | rejected |
| empty then valid checksum | published incorrectly | rejected |

All 14 expected outcomes asserted; py_compile succeeds for both runner versions and test. Original silently overwrites earlier marker values, even allowing an earlier empty checksum to disappear. Require exactly one of each marker per process; reject duplicates regardless of value before statistics/publication. Existing missing/invalid-marker behavior preserved. Local tested patched runner blob 829298f67cef3e0dfc64e470c68cb23437746de1 and test blob dfb46f2e795f45f04e9d6e6bf1be7f0313ee1e66. These are synthetic functional tests, not a measurement of actual Mojo performance. No historical results, canonical suite, graphs or ANALYSIS.md changes; remote CI not verified.

## Reproduce
```sh
git show a624775c747895247368aceb98ec23c1522d430e:experiments/csvagg_scan_access/run_cpu_time_bench.py > /tmp/old-cputime.py
python experiments/csvagg_scan_access/test_cpu_time_duplicate_gate.py /tmp/old-cputime.py original
python experiments/csvagg_scan_access/test_cpu_time_duplicate_gate.py experiments/csvagg_scan_access/run_cpu_time_bench.py fixed
```
