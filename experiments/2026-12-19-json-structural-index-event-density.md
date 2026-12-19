# 2026-12-19 — Category E: event-density sensitivity of SIMD structural indexing

## Question

Does the exact Dec 15–16 C/SSE2 structural-punctuation index outperform an equivalent scalar index across different valid JSON distributions? CONTRIBUTING.md and ANALYSIS.md identify structural pre-indexing as an unresolved Category E algorithm direction; the higher-priority native Linux ARM64 checked-Span scanner still requires Mojo/Pixi and ARM64 hardware, none available in this environment. This is one distinct performance-control experiment, not a rerun of the lexical/guard tests. Baseline main f95940ac7db3393e0e62f1a9a8c9495c2608343d. No canonical code or benchmark data changed.

## Method and actual result

Use unchanged experiments/json_structural_index_control/probe.c (Git blob 01ff324d1e50e75777b858d4850b89c29c9c8439; local git hash verified, SHA-256 e96fa76d69b159ab09d0e267d5aaee19241d2732f964650c530fd4ebb1cbf8a5). Compare to a straightforward single-pass scalar implementation of precisely the same valid-JSON punctuation-offset contract. Both write complete ordered size_t offsets to the same preallocated output buffer. No allocation, JSON parsing, validation, input generation or result checking included in timing. Python ctypes call overhead and per-batch loop overhead are included equally; output is read/compared outside each timed batch. Independent regex consumes complete string tokens, with json.loads verifying fixture validity. 512 generated escape/Unicode fixtures plus three timed corpora passed exact vector comparison. Four warmup calls per variant, 15 paired trials with alternating order, 20 calls per timed trial; all batch outputs checked against full expected index. Median batch time per call (not best case).

Linux x86_64 virtualized AMD EPYC 9V74, pinned logical CPU 0; Clang 17.0.0 (10999b6d034fe318f3d56c83bddb6572593a8bb0), Python 3.13.5, -O3 -msse2. Assembly contains movdqu, pcmpeqb, pmovmskb, rep bsfl for index16; these mnemonics absent from scalar.s. No hardware counters; instruction presence is not a measurement of cycles. Event density = raw count of quotes, backslashes and six punctuation bytes divided by byte length, including those inside strings. Not the same as emitted structural offset density.

| Corpus | bytes | events | offsets | scalar median ms | SSE2 median ms | scalar/SSE2 |
|---|---:|---:|---:|---:|---:|---:|
| dense | 484201 | 324001 (66.91%) | 216001 | 0.6298 | 0.7011 | 0.898 |
| sparse | 556381 | 17601 (3.16%) | 8801 | 0.5123 | 0.0939 | 5.458 |
| escape_heavy | 558001 | 504001 (90.32%) | 12001 | 0.4257 | 0.9772 | 0.436 |

Observed input SHA-256 in table order:
- 0e8ace48a93fb293c4badddac49f95deb148f738d22d4ef7d252c647f0967c5a
- 7c00a7fe2ac24e4e90bceb598bc4b45791f0cdebd42382e5ce83bacf19268a27
- 395d0dc2d1de17cb0c619a96ee88ddf8ab0de4a25bc5c10fd1ad213933927211

Raw batch ms per call (rounded for display):
- dense scalar: 0.6823,0.6097,0.6031,0.6282,0.7129,0.6281,0.6145,0.6234,0.6502,0.6298,0.6416,0.7681,0.6549,0.6205,0.6449
- dense SSE2: 0.6992,0.7137,0.6855,0.7300,0.7082,0.7334,0.6978,0.7533,0.6840,0.7011,0.6831,0.7386,0.7487,0.6906,0.6924
- sparse scalar: 0.6982,0.5332,0.5123,0.4956,0.5123,0.6647,0.4953,0.4921,0.5174,0.5073,0.5172,0.4949,0.5383,0.4950,0.5001
- sparse SSE2: 0.1140,0.1005,0.0916,0.1011,0.0894,0.0939,0.0894,0.1024,0.0974,0.0894,0.0912,0.1057,0.0894,0.0902,0.1081
- escape_heavy scalar: 0.4445,0.5205,0.4205,0.4175,0.4208,0.4427,0.4130,0.4131,0.4258,0.4382,0.5096,0.4173,0.4297,0.4257,0.4231
- escape_heavy SSE2: 0.9865,1.0415,0.9948,0.9524,0.9772,0.9417,0.9998,0.9675,0.9366,0.9822,1.0461,0.9667,0.9472,0.9960,0.9439

## Reproduce

In a temporary working directory copy the unchanged probe.c from the repo, save the following as scalar.c and compare.py, and run:

~~~sh
clang -O3 -msse2 -Wall -Wextra -Werror -shared -fPIC probe.c scalar.c -o index.so
clang -O3 -msse2 -S probe.c -o probe.s
clang -O3 -msse2 -S scalar.c -o scalar.s
python compare.py
~~~

Do not use python -O. Local SHA-256 scalar.c aa5c8992ac9650b5339bd21b68390650d07c5d0c2203cc27e1f2496e718d3e72; compare.py 29ee686ed579e94613a2bc7cd699b18e2f3c32ba57e035667381707f871ecfa7.

~~~c
#include <stddef.h>
/* Valid JSON input only. Same contract as index16. */
size_t scalar_index(const unsigned char *s,size_t n,size_t *out) {
    size_t k=0; unsigned in=0,odd=0;
    for(size_t i=0;i<n;i++) {
        unsigned c=s[i];
        if(c=='\\') { odd^=1; continue; }
        if(c=='"' && !odd) in^=1;
        if(!in && (c=='{' || c=='}' || c=='[' || c==']' || c==':' || c==',')) out[k++]=i;
        odd=0;
    }
    return k;
}
~~~

~~~python
import ctypes as C, json, re, random, os, time, statistics as S, hashlib
from pathlib import Path
cpu=min(os.sched_getaffinity(0)); os.sched_setaffinity(0,{cpu})
lib=C.CDLL(str(Path(__file__).resolve().with_name('index.so')))
funcs=[lib.scalar_index,lib.index16]
for f in funcs:
    f.argtypes=[C.c_char_p,C.c_size_t,C.POINTER(C.c_size_t)]; f.restype=C.c_size_t
pat=re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\]:,]',re.S)
def check(b):
    json.loads(b)
    expected=[m.start() for m in pat.finditer(b) if m.group()[0]!=34]
    out=(C.c_size_t*max(1,len(b)))()
    for f in funcs:
        n=f(b,len(b),out)
        assert list(out[:n])==expected
    return out,len(expected)
rng=random.Random(1912)
for i in range(512):
    s=''.join(rng.choice('a"\\,:[]{}é') for _ in range(i%128))
    check(json.dumps([s,{s:i}],ensure_ascii=False,separators=(',',':')).encode())
print('fixtures=512 cpu=',cpu)
corpora={
 'dense':json.dumps([{'x':i%100,'y':i%7,'z':[1,2,3]} for i in range(18000)],separators=(',',':')).encode(),
 'sparse':json.dumps([{'s':'a'*240+'é'+str(i%100)} for i in range(2200)],ensure_ascii=False,separators=(',',':')).encode(),
 'escape_heavy':json.dumps([{'s':'a"\\,:[]{}'*24,'i':i%10} for i in range(2000)],separators=(',',':')).encode(),
}
for name,b in corpora.items():
    out,n=check(b)
    expected=list(out[:n]); results=[[],[]]
    for f in funcs:
        for _ in range(4): assert f(b,len(b),out)==n
    for i in range(15):
        for j in ([0,1] if i%2==0 else [1,0]):
            f=funcs[j]; start=time.perf_counter_ns()
            for _ in range(20): got=f(b,len(b),out)
            elapsed=(time.perf_counter_ns()-start)/20
            assert got==n and list(out[:n])==expected
            results[j].append(elapsed/1e6)
    print(name,'bytes',len(b),'sha256',hashlib.sha256(b).hexdigest(),'offsets',n)
    print('scalar ms',','.join(f'{x:.4f}' for x in results[0]),'median',round(S.median(results[0]),4))
    print('simd ms',','.join(f'{x:.4f}' for x in results[1]),'median',round(S.median(results[1]),4),'scalar/simd',round(S.median(results[0])/S.median(results[1]),3))
~~~

## Conclusion and limits

Reject unconditional "SIMD indexing is faster" for this implementation. Sparse lexical events permit large savings; event-heavy inputs incur scalar bit traversal despite vector classification, consistent with the observed slowdown. Escape-heavy input has few emitted offsets but many candidate events, so output index density alone is not a sufficient workload descriptor. The three corpora also differ in other ways (branch patterns, working set, output size); no controlled causal attribution to event density alone, no universal threshold. Dense median difference is modest in a shared virtualized run; not a regression claim. The sparse and escape-heavy observations are control-specific. This is not a full JSON parse, not the canonical Category E corpus, not a language benchmark; no Mojo/ARM64 execution or extrapolation. Next measure same pinned Mojo port and real corpus, include index construction/storage and downstream parse, and deliberately vary raw event density and escape distribution while controlling bytes and emitted offsets. No canonical results, charts, ANALYSIS.md or benchmark code changed.
