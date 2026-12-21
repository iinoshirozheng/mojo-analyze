# 2026-12-21 — Category E: prefix-XOR mask filtering of JSON punctuation

## Question and result

Can we remove the per-event walk over punctuation inside JSON strings, without changing the exact ordered output contract? This follows Dec 20's fixed-size/fixed-output density experiment. Canonical native ARM64 scanner investigation remains higher priority but host has no Mojo, Pixi or native ARM64. Main after radar/index: 685f3cdc2ec8deabe1e1492239a70845eb31f93c.

Compare the unchanged Dec 15 C/SSE2 index16 (Git blob 01ff324d1e50e75777b858d4850b89c29c9c8439, verified by local git hash-object) with a new mask_index. Classify bytes identically. Visit only backslashes to determine escaped quotes, keep parity across blocks, prefix-XOR the unescaped quote mask to mark string interiors, then enumerate only punctuation outside strings. This is a specific control algorithm, not a full parser.

Linux x86_64 AMD EPYC 9V74, pinned CPU 0, Clang 17.0.0 (10999b6d034fe318f3d56c83bddb6572593a8bb0), Python 3.13.5. Four warmups per variant/corpus; 15 paired trials × 12 calls, alternating variant order and deterministic shuffled corpus order. Equal preallocated output, ctypes overhead included equally; verify exact ordered offsets outside timing for every batch. Independent regex string-token oracle plus json.loads; 8,740 generated valid fixtures (52,440 expected offsets per variant), all passed, including backslash runs of lengths 0–64 and varied prefix positions and Unicode. Six timed corpora, 180 checked measurement batches. No timing of parsing/allocation or validation. Assembly includes movdqu, pcmpeqb, pmovmskb, rep bsfl and shift operations.

| Payload punctuation per 64-byte slot | bytes | offsets | original SSE2 median ms | mask SSE2 median ms | original/mask |
|---|---:|---:|---:|---:|---:|
|0|548865|8193|0.105612|0.110237|0.9580|
|16|548865|8193|0.627363|0.114888|5.4607|
|32|548865|8193|0.962481|0.111339|8.6446|
|48|548865|8193|1.216389|0.115445|10.5366|
|64|548865|8193|1.158060|0.114328|10.1293|
|escape-heavy (separate)|421889|4097|0.716010|0.442808|1.6170|

First five corpus SHA256 match Dec 20 exactly. Escape-heavy SHA256 b97dc2bcd055a8cb307138be39bfe8de90b4760f4fe1371522e68e8baf3d8486. Mask source local SHA256 0a7d6e8d927f31b298f4804d51b6fa61c89999bb4d738b3a08bab0073ce0e3f5; test local SHA256 73d6a2d3c00d1aad1a80deb046369c279d39e871464d47f46b25adeabb76fa57.

Raw ms/call, all 15 trials retained:
~~~text
0 baseline 0.100172,0.101632,0.109512,0.101410,0.104432,0.107766,0.105612,0.103956,0.100589,0.121979,0.114363,0.101295,0.116309,0.144842,0.115287
0 mask 0.110148,0.106596,0.124496,0.108430,0.106878,0.131520,0.109050,0.119516,0.110237,0.117130,0.110424,0.107092,0.129794,0.119496,0.106438
16 baseline 0.674765,0.630807,0.639748,0.611040,0.585880,0.681907,0.772750,0.592415,0.682727,0.626636,0.627363,0.612836,0.622395,0.661803,0.613080
16 mask 0.112903,0.114507,0.121258,0.106582,0.108358,0.140119,0.114888,0.111021,0.117918,0.131649,0.110003,0.108572,0.152866,0.116656,0.117499
32 baseline 1.518347,0.883622,0.908969,0.979762,0.967368,0.882564,0.974400,0.962481,1.003637,0.911570,0.877083,0.942200,1.067226,0.973060,0.893947
32 mask 0.137450,0.116650,0.114839,0.109151,0.110353,0.109319,0.193927,0.111339,0.109490,0.132012,0.106955,0.109231,0.800206,0.112667,0.108049
48 baseline 1.137841,1.155957,1.142300,1.282377,1.144140,1.216389,1.379809,1.329136,1.288385,1.341189,1.293707,1.153414,1.224645,1.179596,1.172135
48 mask 0.121159,0.113945,0.107885,0.108091,0.111674,0.143712,0.109351,0.116076,0.118495,0.107095,0.114417,0.120208,0.118329,0.115445,0.146015
64 baseline 1.158060,1.186884,1.150645,1.091765,1.136664,1.109987,1.334253,1.295654,1.216957,1.114212,1.181668,1.113288,1.202431,1.151327,1.177168
64 mask 0.128932,0.114344,0.163214,0.109200,0.108610,0.114328,0.111455,0.111954,0.197961,0.122658,0.121111,0.107698,0.110234,0.140271,0.106695
escape baseline 0.728068,1.721847,0.791848,0.660614,0.688656,1.087253,0.771073,0.762447,0.689295,0.662112,0.669955,0.716010,0.745478,0.693738,0.685168
escape mask 0.446506,0.448472,0.496953,0.414333,0.416033,0.415924,0.465017,0.508113,0.519757,0.416351,0.442808,0.454861,0.425050,0.416890,0.425042
~~~

## Reproduction

Copy experiments/json_structural_index_control/probe.c into a temporary directory. Save the following blocks as mask.c and test.py. Run:
~~~sh
clang -O3 -msse2 -Wall -Wextra -Werror -shared -fPIC probe.c mask.c -o index.so
clang -O3 -msse2 -S mask.c -o mask.s
python test.py
~~~
Do not use python -O.

~~~c
#include <emmintrin.h>
#include <stddef.h>
static unsigned eq(__m128i v, int c) {
    return (unsigned)_mm_movemask_epi8(_mm_cmpeq_epi8(v, _mm_set1_epi8((char)c)));
}
/* Valid JSON only; same output contract as index16. */
size_t mask_index(const unsigned char *s, size_t n, size_t *out) {
    size_t k=0; unsigned in=0, carry=0;
    for(size_t b=0;b<n;) {
        size_t len=n-b<16?n-b:16;
        unsigned q=0,bs=0,p=0;
        if(len==16) {
            __m128i v=_mm_loadu_si128((const __m128i *)(s+b));
            q=eq(v,'"'); bs=eq(v,'\\');
            p=eq(v,'{')|eq(v,'}')|eq(v,'[')|eq(v,']')|eq(v,':')|eq(v,',');
        } else for(size_t j=0;j<len;j++) {
            unsigned bit=1u<<j;
            switch(s[b+j]) {
            case '"': q|=bit; break; case '\\': bs|=bit; break;
            case '{': case '}': case '[': case ']': case ':': case ',': p|=bit;
            }
        }
        /* Scan backslashes only. Incoming parity applies to lane zero. */
        unsigned odd=carry, prev=0, slash=bs;
        if(carry && !(bs&1u)) q &= ~1u;
        carry=0;
        while(slash) {
            unsigned j=__builtin_ctz(slash), bit=1u<<j;
            slash &= slash-1;
            if(j!=prev) odd=0;
            odd ^= 1u;
            prev=j+1;
            if(!(bs&(bit<<1))) {
                if(odd) q &= ~(bit<<1);
                if(j+1==len) carry=odd;
            }
        }
        /* Inclusive prefix XOR of unescaped quotes gives string state. */
        unsigned mask=q;
        mask^=mask<<1; mask^=mask<<2; mask^=mask<<4; mask^=mask<<8;
        if(in) mask=~mask;
        in=(mask>>(len-1))&1u;
        unsigned emit=p&~mask;
        while(emit) {
            unsigned j=__builtin_ctz(emit); emit&=emit-1; out[k++]=b+j;
        }
        b+=len;
    }
    return k;
}
~~~

~~~python
import ctypes as C, hashlib, json, os, random, re, statistics as S, time
from pathlib import Path
cpu=min(os.sched_getaffinity(0)); os.sched_setaffinity(0,{cpu})
lib=C.CDLL(str(Path(__file__).resolve().with_name('index.so')))
funcs=[lib.index16,lib.mask_index]
for f in funcs:
    f.argtypes=[C.c_char_p,C.c_size_t,C.POINTER(C.c_size_t)]; f.restype=C.c_size_t
pat=re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\]:,]',re.S)
fixtures=offsets=0
def check(b):
    global fixtures,offsets
    json.loads(b)
    expected=[m.start() for m in pat.finditer(b) if m.group()[0]!=34]
    out=(C.c_size_t*max(1,len(expected)))()
    for f in funcs:
        assert f(b,len(b),out)==len(expected) and list(out)[:len(expected)]==expected
    fixtures+=1; offsets+=len(expected)
for a in range(32):
    for n in range(65):
        for suffix in ['"x,{}','x[]','']:
            check(json.dumps(['a'*a+'\\'*n+suffix,{'x':0}],ensure_ascii=False,separators=(',',':')).encode())
rng=random.Random(21)
for i in range(2500):
    s=''.join(rng.choice('a"\\,:[]{}é') for _ in range(i%180))
    check(json.dumps([s,{s:i}],ensure_ascii=False,separators=(',',':')).encode())
print('fixtures',fixtures,'offsets',offsets,'cpu',cpu)
rng=random.Random(20261220)
slots=[]
for _ in range(8192):
    order=list(range(64)); rng.shuffle(order); slots.append(order)
corpora=[]; reference=None
for count in (0,16,32,48,64):
    payloads=[]
    for order in slots:
        s=bytearray(b'a'*64)
        for j in order[:count]: s[j]=b'{}[]:,'[j%6]
        payloads.append(bytes(s))
    b=b'['+b','.join(b'"'+s+b'"' for s in payloads)+b']'
    assert json.loads(b)==[s.decode() for s in payloads]
    expected=[m.start() for m in pat.finditer(b) if m.group()[0]!=34]
    if reference is None: reference=expected
    assert reference==expected
    corpora.append((str(count),b,expected))
# Separate escape-heavy corpus, not part of controlled-density series.
b=json.dumps(['\\"'*24+'{}[]' for _ in range(4096)],separators=(',',':')).encode()
corpora.append(('escape',b,[m.start() for m in pat.finditer(b) if m.group()[0]!=34])); json.loads(b)
results=[[[],[]] for _ in corpora]
outs=[]
for name,b,expected in corpora:
    out=(C.c_size_t*len(expected))(); outs.append(out)
    for f in funcs:
        for _ in range(4): assert f(b,len(b),out)==len(expected) and list(out)==expected
rng=random.Random(1912)
for trial in range(15):
    order=list(range(len(corpora))); rng.shuffle(order)
    for i in order:
        _,b,expected=corpora[i]; out=outs[i]
        for j in ([0,1] if trial%2==0 else [1,0]):
            f=funcs[j]; start=time.perf_counter_ns()
            for _ in range(12): got=f(b,len(b),out)
            ms=(time.perf_counter_ns()-start)/12/1e6
            assert got==len(expected) and list(out)==expected
            results[i][j].append(ms)
for (name,b,expected),(a,z) in zip(corpora,results):
    print(name,len(b),len(expected),hashlib.sha256(b).hexdigest(),f'{S.median(a):.6f}',f'{S.median(z):.6f}',f'{S.median(a)/S.median(z):.4f}')
    print('baseline',','.join(f'{x:.6f}' for x in a)); print('mask',','.join(f'{x:.6f}' for x in z))
~~~

## Conclusion
Filtering in-string punctuation before scalar enumeration largely removes the controlled interior-punctuation sensitivity in this implementation: 0.110–0.115 ms across five levels versus 0.106–1.216 ms baseline. Sparse case slightly slower in median (do not infer a reliable small regression on shared host); separate escape-heavy case still spends time visiting backslashes. This is a mechanism-level intervention, not a general SIMD speedup or a comparison against the scalar variant from a different run. Not a proof of microarchitectural causality; no counters. No malformed JSON or new guard-page checks; old guard tests apply only to old implementation, rerun on new variant before deployment. No Mojo codegen, native ARM64, complete parser or real corpus timings. No canonical results, charts, benchmark code, or ANALYSIS.md changed.
