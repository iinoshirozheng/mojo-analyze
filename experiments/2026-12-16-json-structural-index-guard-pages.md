# 2026-12-16 — Category E SIMD structural index: guard-page boundary control

## Question

Can the exact C/SSE2 index16 implementation from yesterday's experiment safely handle logical input endings at an inaccessible page, while preserving exact structural offsets? This is a distinct physical memory-boundary check, not a repeat of the lexical-state oracle. CONTRIBUTING.md / ANALYSIS.md prioritize Category E structural pre-indexing and the unresolved native Linux ARM64 scanner; Mojo, Pixi and native ARM64 are unavailable here. Choose the next ranked feasible Category E control. Baseline main aeb1380d8a44d49b41092c3cf0a7490a990b32bf. No change to canonical code.

## Method

Use unchanged experiments/json_structural_index_control/probe.c (Git blob 01ff324d1e50e75777b858d4850b89c29c9c8439, local SHA-256 e96fa76d69b159ab09d0e267d5aaee19241d2732f964650c530fd4ebb1cbf8a5). Compile with Clang 17.0.0 (10999b6d034fe318f3d56c83bddb6572593a8bb0) on Linux x86_64, Python 3.13.5. Allocate three pages for input and output, protect first/third pages with mprotect(PROT_NONE). Place each valid JSON input both immediately after the leading guard and immediately before the trailing guard. Place output buffer's last expected slot immediately before a guard. This intentionally tests a stronger exact-output-size property for valid fixtures, not a general caller-capacity contract; existing probe recommends n slots. Compare ordered punctuation byte offsets to Python regex string-token oracle plus json.loads. Vary all 16 tail residues, input lengths 2–257, 32 prefix lengths × 34 backslash lengths and 32 near-page lengths. Test zero-length with inaccessible pointers (no dereference). Negative controls deliberately access guarded addresses in separate child processes; require SIGSEGV for both one-byte read and write. No timings.

Reproduce on Linux x86_64 (shell from repo root):

~~~sh
cd experiments/json_structural_index_control
clang -O3 -msse2 -Wall -Wextra -Werror -shared -fPIC probe.c -o probe.so
ulimit -c 0
python guard_test.py
~~~

Do not use python -O: assertions are the validation gate.

## Result

Actual stdout:
~~~text
cases=2752 offsets=18560 residues=16 zero_length=pass guard_negative_controls=2
~~~

1,376 valid fixtures × 2 placements; all exact output offsets matched; no observed guard faults in tested calls. Zero-length passed. Both child negative controls exited -11 (SIGSEGV). Tested guard checks distinguish accessible and inaccessible memory. The source uses a full-width load only when 16 bytes remain; scalar tail processes logical bytes. No new assembly inspection was needed for unchanged implementation; yesterday's codegen confirmed SSE2. The script does not detect within-page out-of-range accesses on the unguarded side of each placement, and is not a proof of safety for all inputs; invalid JSON, arbitrary buffer sizes and concurrency not tested. No Mojo/ARM64 execution, no performance result, no claim of language safety. Local guard_test.py SHA-256 a887bf1c9a7a914026fff87571244a4c7cb564a5e18ed832f258184144ae3b7a; Git blob eb2e675bfe6256790cddad5d5ac40e90818637e6.

## Conclusion

Guard-page checks complement exact offset correctness by exposing physical overreads/overwrites that ordinary padded allocations may tolerate. This specific scalar-tail SSE2 reference passed the tested boundaries. For a pinned Mojo SIMD port, repeat both correctness and physical boundary tests with no unverified padding assumptions before making timing claims; if intentionally using padded input, make padding a documented and measured contract. Native ARM64 scanner remains separately prioritized. No canonical results, code, charts or ANALYSIS.md changed.
