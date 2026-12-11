# 2026-12-11 — Scanner CPU-time diagnostic count preflight

## Question

Does the independent ARM64 scanner CPU-time runner reject nonsensical trial counts before starting subprocesses, and does its reported warmup count match actual execution? The canonical benchmark CLI was previously tested in the Nov 7 count-preflight note; this is a separate research-only runner and a distinct unpatched path. Prior Dec 2/3/10 scanner protocol tests covered checksum/timing/duplicate markers, not counts.

Canonical native region-clock and scanner codegen work remains higher priority but this Linux x86_64 environment lacks Mojo, Pixi and native ARM64; no native measurements attempted.

## Method

Main after radar: 5592e7de131faef3345d853ffbff97635d28ebcf. Fetched original runner and checked local git hash-object: 829298f67cef3e0dfc64e470c68cb23437746de1. Python 3.13.5, allowed CPUs 0–4, actual taskset and subprocess. Each executable fixture emits a fixed positive synthetic wall sample 0.25 and checksum 42 and appends a line to a call-counter file. Seed output with sentinel bytes. Assert exact per-variant trial arrays, checksum, recorded count, actual process launches and existing output preservation for failures. Five cases per version; the initial combined tool invocation timed out after all original cases printed, so fixed cases and syntax checks were run separately.

| Warmup | Trials | Original | Fixed |
|---:|---:|---|---|
| 0 | 1 | published, 6 children | published, 6 children |
| 1 | 2 | published, 12 children | published, 12 children |
| -1 | 2 | published incorrect metadata, 9 children | CLI rejection, 0 children |
| 0 | 0 | StatisticsError, 3 children | CLI rejection, 0 children |
| 0 | -1 | StatisticsError, 3 children | CLI rejection, 0 children |

All ten case outcomes matched assertions. Zero warmup and one measured trial remain valid. Negative warmup silently resulted in zero warmup iterations but the metadata recorded -1. Nonpositive trials incurred three unnecessary correctness probes before failure. The fixed runner uses argparse errors immediately after argument parsing, prior to affinity and subprocess work, with no publication on invalid counts.

Local tested fixed runner blob aa7dc099641d5025a943065bdfe65ea5b499cccc; test blob ccc2e39e88b470f3ee83800ca03c88c981859e4e. Both runners and test pass py_compile. No new native performance/codegen claim, no canonical benchmark results, charts or ANALYSIS.md changes. Remote CI not yet verified.

## Reproduce

```sh
git show 5592e7de131faef3345d853ffbff97635d28ebcf:experiments/csvagg_scan_access/run_cpu_time_bench.py > /tmp/old-cputime.py
python experiments/csvagg_scan_access/test_cpu_time_counts.py /tmp/old-cputime.py original
python experiments/csvagg_scan_access/test_cpu_time_counts.py experiments/csvagg_scan_access/run_cpu_time_bench.py fixed
```

Next: actual region-scoped CPU/wall and assembly comparison on native ARM64, using checksum-verified controls. Avoid further protocol changes unless a new independently demonstrated defect warrants them.
