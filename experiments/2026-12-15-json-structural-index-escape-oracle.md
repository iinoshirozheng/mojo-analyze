# 2026-12-15 — Category E structural punctuation index: cross-block escape oracle

## Question and scope

Can a 16-byte SIMD classification pass produce exactly the JSON structural punctuation offsets outside strings, including odd/even backslash runs crossing block boundaries? CONTRIBUTING.md and ANALYSIS.md identify structural pre-indexing as an unresolved Category E algorithm candidate after inlining, pointer access and hash-table interventions. Read current Mojo source (blob e6013b1772793829c47a7c25e2fc7a01ef0367cb, skip_string/skip_value). Highest-priority native ARM64 Category D experiment remains blocked by unavailable Mojo, Pixi and ARM64 hardware. Select this distinct canonical Category E question rather than repeat yesterday's scalar bounds-check control. Baseline c0a9c4ae89775274a667f7db1eab4532c279aac7.

## Method

C/SSE2 mechanism control, not Mojo execution or a complete JSON parser. Classify quotes, backslashes and six punctuation bytes using 16-byte comparisons and bit masks; iterate set bits in order. Carry in-string state, last event offset and contiguous backslash parity across blocks; reset parity across gaps; scalar tail avoids a full-width load beyond logical length. Output ordered byte offsets only (caller provides at least n size_t slots). Valid JSON input assumed; no validation, token indexing for numbers/keywords, aggregation, or Unicode decoding. Compare exact full output vector against an independent Python regex that consumes complete string tokens, plus json.loads to validate each generated fixture. This is more stringent than a checksum-only check. Inputs include all length 0–5 strings over nine characters, 32 prefix lengths x 34 backslash-run lengths x 5 suffixes, and 2,000 deterministic randomized nested UTF-8/ASCII-escaped cases.

Linux x86_64, Clang 17.0.0 (10999b6d034fe318f3d56c83bddb6572593a8bb0), Python 3.13.5. No Mojo/Pixi, no ARM64 execution. Reproduce from experiments/json_structural_index_control:

~~~sh
clang -O3 -msse2 -Wall -Wextra -Werror -shared -fPIC probe.c -o probe.so
clang -O3 -msse2 -S probe.c -o probe.s
python test.py
grep -E 'movdqu|pcmpeqb|pmovmskb|bsfl' probe.s
~~~

## Results

73,870 valid JSON fixtures; 789,370 exact structural punctuation offsets matched; no mismatches. Assembly includes movdqu, pcmpeqb, pmovmskb, and rep bsfl for sparse event traversal. Verified native x86_64 behavior and vector classification; no timings, no claim of speedup. The scalar event loop still processes quotes/backslashes and all punctuation, and materializing an index has memory cost. No guard-page/invalid-input tests, exhaustive Unicode coverage, or ARM64/NEON codegen. The oracle validates punctuation positions only, not full parser semantics. The canonical Mojo scanner and data generator were not changed.

Local SHA-256: probe.c e96fa76d69b159ab09d0e267d5aaee19241d2732f964650c530fd4ebb1cbf8a5; test.py a4bb2eb89ff2d2c7872c3635ad64a4cf18fd2228898c67e896023edd71c7570a; probe.s e913b42d3659817273b9cb57af677b949b6063d2f5dd6bf45930f3af93af2e80.

## Conclusion

A SIMD classification pass plus explicit cross-block escape state is a feasible correctness control for Category E structural pre-indexing on this x86_64 implementation. It does not establish that indexing is faster than the scalar parser, or that Mojo will generate similar code. Next port the same contract to a pinned Mojo SIMD implementation, check all offsets against this oracle, then compare end-to-end type/amount extraction and aggregation on the identical corpus with independent expected results, accounting for index allocation and construction. Keep native ARM64 scanner investigation separately prioritized. No canonical results, charts, benchmark code or ANALYSIS.md changed.
