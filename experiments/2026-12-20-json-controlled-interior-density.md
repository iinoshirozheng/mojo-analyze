# 2026-12-20 — Category E: controlled interior-punctuation density

## Question and baseline

Does the Dec 19 C/SSE2 structural-index slowdown remain when input length, string boundaries, all emitted offsets, and output buffer size are held constant? This is the specific causal-control follow-up suggested by the previous experiment, not a duplicate of its heterogeneous corpus comparison. Canonical CONTRIBUTING.md / ANALYSIS.md still identify the ARM64 checked-Span scanner as priority; this host has neither Mojo/Pixi nor ARM64 execution. Category E structural pre-indexing remains an open algorithm direction. Main after today's radar: 75464a4b8c587b65792ccf882f16f4bdb15afeaf.

## Method

Unchanged Dec 15 probe.c Git blob 01ff324d1e50e75777b858d4850b89c29c9c8439 verified locally; SHA256 e96fa76d69b159ab09d0e267d5aaee19241d2732f964650c530fd4ebb1cbf8a5. Scalar reference copied from Dec 19 note (SHA256 aa5c8992ac9650b5339bd21b68390650d07c5d0c2203cc27e1f2496e718d3e72). Five corpora of 8192 strings of 64 ASCII bytes each; replace 0/16/32/48/64 letters per slot with JSON punctuation that is legal inside strings (no quotes or backslashes). Nested seeded random placement; same positions for quotes, separators and brackets at every level. All are 548865 bytes and identical ordered list of 8193 emitted offsets, checked by Python json.loads and independent string-token regex oracle. Exact-size output reused. Four checked warmups per variant/corpus; 15 paired trials, 12 calls each (180 per variant/corpus), corpus order randomized deterministically each trial, variant order alternated. After every batch check full index outside timing (not every timed call). No parsing or allocation timed, ctypes overhead included equally. Linux x86_64 shared AMD EPYC 9V74, affinity CPU 0, Python 3.13.5, Clang 17.0.0 10999b6d034fe318f3d56c83bddb6572593a8bb0 -O3 -msse2. Assembly inspection confirmed movdqu, pcmpeqb, pmovmskb, rep bsfl; no hardware counters.

## Results (median milliseconds per call)

| Punctuation bytes per string | candidate events | raw event density | scalar | SSE2 | scalar/SSE2 |
|---:|---:|---:|---:|---:|---:|
| 0 | 24577 | 4.48% | 0.475884 | 0.101918 | 4.6693 |
| 16 | 155649 | 28.36% | 0.484683 | 0.635424 | 0.7628 |
| 32 | 286721 | 52.24% | 0.492425 | 0.887538 | 0.5548 |
| 48 | 417793 | 76.12% | 0.481426 | 1.151657 | 0.4180 |
| 64 | 548865 | 100% | 0.469432 | 1.126861 | 0.4166 |

All five corpus and 150 measured batch outputs matched exact ordered offsets. SHA256 in level order:
- b7d9ddb96e7a01304a7937c9421c95a8649998557033987a2d3df36e530f0a7c
- 77890aa3166f62c9a7e2b13ab232bd880376edea01de93abd895ddd80db431bd
- 7c8fd8ceda635581466bbb7ed0894ab923a2da4f2ed51289f854547c1b0c9d25
- bbb3e08134e2195b77b03b3c1793067f61a9c10607dfa5950efd4e32e7cee79c
- 1d3050a61c896cc16ee653f056e1fed1c78e7060001a384d5e3b5e02f5b1aeba

Raw trial ms/call, scalar then SSE2:
~~~text
0 scalar 0.484129,0.469509,0.469091,0.480398,0.494816,0.465067,0.492608,0.534505,0.467285,0.475436,0.462472,0.499244,0.475884,0.482541,0.459558
0 sse2 0.101736,0.121113,0.118151,0.101324,0.099981,0.102441,0.101765,0.106365,0.107996,0.100310,0.100085,0.100073,0.114251,0.103472,0.101918
16 scalar 0.544289,0.505378,0.503095,0.461417,0.551786,0.469156,0.460441,0.486454,0.473131,0.515489,0.475289,0.486630,0.477855,0.460836,0.484683
16 sse2 0.635424,0.654683,0.632663,0.617676,0.676916,0.628284,0.599193,0.638732,0.650970,0.663680,0.653442,0.649955,0.626586,0.598693,0.619034
32 scalar 0.476678,0.505307,0.492425,0.474026,0.504626,0.500694,0.497942,0.489586,0.468872,0.494578,0.509072,0.468482,0.483225,0.507831,0.474653
32 sse2 0.856454,0.939060,0.869256,0.934878,0.877442,0.906864,0.877703,0.914714,0.906622,0.872374,0.866329,0.887538,0.899940,0.912923,0.871012
48 scalar 0.481426,0.499661,0.464624,0.516802,0.497016,0.462590,0.521003,0.487212,0.460473,0.473107,0.485302,0.466744,0.466867,0.522090,0.480986
48 sse2 1.125531,1.150655,1.149558,1.142538,1.157270,1.105254,1.156769,1.124768,1.103814,1.151657,1.174803,1.173293,1.200578,1.156828,1.222206
64 scalar 0.493102,0.464232,0.496533,0.475919,0.469432,0.462667,0.462663,0.460004,0.479985,0.462207,0.473540,0.459688,0.485249,0.459840,0.501084
64 sse2 1.156179,1.103260,1.235847,1.134160,1.126861,1.103187,1.163005,1.120112,1.148653,1.090201,1.166807,1.090797,1.116213,1.096722,3.660648
~~~

## Reproduction

Copy probe.c, scalar_density_control.c and controlled_density.py from experiments/json_structural_index_control into a temporary directory; run:
~~~sh
clang -O3 -msse2 -Wall -Wextra -Werror -shared -fPIC probe.c scalar_density_control.c -o index.so
clang -O3 -msse2 -S probe.c -o probe.s
python controlled_density.py
~~~
Do not use python -O. Local script SHA256 80f42219fc0a97fe6bc84b4256e0ee19702660ad4259b29ab1a126e8541148cc.

## Interpretation

The slowdown persists despite identical bytes count, output index and quote boundaries. The intervention changes only valid in-string ASCII payload characters and thus candidate event count/pattern; scalar remains around 0.47–0.49 ms while SSE2 varies ~0.10–1.15 ms. The measured crossover is bracketed between 4.48% and 28.36% for these specific corpora, not a universal threshold; branch predictability, clustering and event traversal all change with the intervention, so no exclusive microarchitectural attribution. Last level includes one slow SSE2 trial; median retains it without filtering, and no claim that 100% density is reliably faster than 76%. This supports testing density at constant output and bytes, not adopting an adaptive threshold from these data. No escapes varied, no malformed data, no full parser, no Mojo/ARM64 measurement, no canonical results/ANALYSIS.md/benchmark code changes. Next use native Mojo port and real corpora; evaluate mask-level string filtering to avoid visiting interior punctuation, then repeat correctness and boundary tests.
