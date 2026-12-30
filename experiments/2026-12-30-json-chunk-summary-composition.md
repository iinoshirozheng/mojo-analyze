# 2026-12-30 — Category E: composable lexical-state chunk summaries

## Question and scope

Can independently computed four-state summaries of the existing C/SSE2 prefix-XOR scanner be composed in arbitrary ordered tree shapes without changing final lexical state or exact structural offsets? Dec 29 tested sequential streaming with incoming state supplied at scan time; the present test computes a chunk's result for every possible incoming state, then composes those summaries without rescanning bytes. This is a correctness control for a potential parallel prefix/merge design, not a parallel runtime or performance benchmark.

Canonical priority remains the Category D native ARM64 scanner region-clock diagnostic (CONTRIBUTING.md); local host is x86_64, Mojo and Pixi unavailable. Reviewed ANALYSIS.md headings/open hypotheses, latest commit history, Dec 29 and Dec 21 experiments, 14 prior briefs and today's candidates. Main after radar/index: bba6837875da47f1a1fef1a620d236fceb7e29e6.

A summary consists of byte length and four rows indexed by (inside_string, odd_backslash_parity). Each row contains the outgoing state and ordered local punctuation offsets. Composition selects the right summary row using the left outgoing state, concatenates offsets with right positions translated by left length, and adds lengths. Empty summary is identity. The composition is associative by function composition and offset translation, but the scanner must implement the intended transition on arbitrary incoming states, including those not encountered in complete valid JSON. Test all four rows against an independent scalar oracle, then compare ordered folds with the direct summary of the concatenated bytes. These byte fragments are not assumed to be complete JSON.

## Observed evidence

Linux x86_64 AMD EPYC 9V74, Python 3.13.5, Clang 17.0.0 (10999b6d034fe318f3d56c83bddb6572593a8bb0). Recreated Dec 21 mask.c and Dec 29 chunk.c byte-identically (SHA256 below). No change to scanner source beyond the already-tested Dec 29 streaming variant. Assembly includes movdqu, pcmpeqb and pmovmskb. Test script passed without Python optimization:
- 5,461 exhaustive byte fragments, lengths 0–6 over four symbols (ordinary byte, quote, backslash, comma); 36,409 ordered two-way split compositions checked.
- 633 distinct valid JSON documents, including escape runs, UTF-8, long whitespace and empty chunks; 13,293 partition layouts checked with left, right and balanced tree association against direct four-row summary.
- 73,444 actual C calls/direct state-oracle checks (summary memoization enabled), 182,560 local offsets checked across those calls; all 16 length residues covered.
- Independent regex token oracle verifies the valid-document initial-state result (complete exact ordered offsets and terminal state), not just count or checksum.

No timings, no parallel scheduling, no Mojo/ARM64 execution. Four scans per independently summarized chunk and four sets of offsets may be expensive; this establishes neither work-efficiency nor a speedup. No validation of malformed JSON, capacity failures, offset overflow, memory ownership or concurrency safety. A future implementation could compress the transition/output representation, but that is a separate hypothesis.

## Reproduction

Save the C block from experiments/2026-12-21-json-prefix-xor-mask-filter.md as mask.c including trailing newline. Apply the exact transformation from experiments/2026-12-29-json-prefix-xor-chunk-partitions.md to generate chunk.c. Then:

~~~sh
clang -O3 -msse2 -Wall -Wextra -Werror -shared -fPIC mask.c chunk.c -o index.so
clang -O3 -msse2 -S chunk.c -o chunk.s
python3 test.py
sha256sum mask.c chunk.c test.py
~~~

Save as test.py (do not run with Python -O):

~~~python
import ctypes as C, itertools, json, random, re, hashlib, struct
from pathlib import Path
from functools import lru_cache
lib=C.CDLL(str(Path(__file__).resolve().with_name('index.so')))
class State(C.Structure):
    _fields_=[('base',C.c_size_t),('inside',C.c_uint),('carry',C.c_uint)]
chunk=lib.chunk_index; chunk.argtypes=[C.c_char_p,C.c_size_t,C.POINTER(C.c_size_t),C.POINTER(State)]; chunk.restype=C.c_size_t
STATES=tuple(itertools.product(range(2),repeat=2))
checks=0; offsets=0; residues=set(); pairs=0; partitions=0; calls=0
@lru_cache(maxsize=32768)
def summary(b):
    global checks,offsets,calls
    out=(C.c_size_t*max(1,len(b)))(); rows=[]
    for inside,slash in STATES:
        st=State(0,inside,slash); k=chunk(b,len(b),out,C.byref(st)); calls+=1
        got=tuple(out[:k]); exp=[]; i,p=inside,slash
        for j,x in enumerate(b):
            if x==34 and not p: i^=1
            if x in b'{}[]:,' and not i: exp.append(j)
            p=(p^1) if x==92 else 0
        assert (st.base,st.inside,st.carry,got)==(len(b),i,p,tuple(exp))
        rows.append((2*i+p,got)); checks+=1; offsets+=k
    residues.add(len(b)%16)
    return len(b),tuple(rows)
def compose(a,b):
    n,x=a; m,y=b
    return n+m,tuple((y[s][0],o+tuple(n+j for j in y[s][1])) for s,o in x)
def fold(xs):
    if not xs: return summary(b'')
    if len(xs)==1: return xs[0]
    mid=len(xs)//2
    return compose(fold(xs[:mid]),fold(xs[mid:]))
for n in range(7):
    for a in itertools.product(b'a"\\,',repeat=n):
        b=bytes(a); target=summary(b)
        for j in range(n+1):
            assert compose(summary(b[:j]),summary(b[j:]))==target
            pairs+=1
rng=random.Random(20261230); docs=[]
for a in range(16):
    for n in range(33):
        docs.append(json.dumps(['a'*a+'\\'*n+'"{},[]é',{'x':n}],ensure_ascii=False,separators=(',',':')).encode())
for n in range(100):
    s=''.join(rng.choice('a"\\,:[]{}é\n') for _ in range(n))
    docs.append(json.dumps([s,{'z':[n,True,None]}],ensure_ascii=False,separators=(',',':')).encode())
docs.extend([b'0',b'[]',b'{}',b'""',b' [0] '+b' '*4096]); docs=list(dict.fromkeys(docs))
pat=re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\]:,]',re.S); digest=hashlib.sha256()
for b in docs:
    json.loads(b); digest.update(struct.pack('<Q',len(b))+b)
    target=summary(b); exp=tuple(m.start() for m in pat.finditer(b) if m.group()[0]!=34)
    assert target[1][0]==(0,exp)
    layouts=[[b], [b'',b,b'']]
    for width in (1,2,3,7,15,16,17,31,32,33,64): layouts.append([b[j:j+width] for j in range(0,len(b),width)])
    for _ in range(8):
        parts=[]; j=0
        while j<len(b):
            k=rng.randint(1,35); parts.extend([b'',b[j:j+k]]); j+=k
        layouts.append(parts)
    for parts in layouts:
        xs=[summary(c) for c in parts]
        left=summary(b''); right=summary(b'')
        for x in xs: left=compose(left,x)
        for x in reversed(xs): right=compose(x,right)
        assert left==right==fold(xs)==target
        partitions+=1
print('exhaustive_strings',sum(4**n for n in range(7)),'split_pairs',pairs,'valid_docs',len(docs),'partition_layouts',partitions,'direct_state_checks',checks,'C_calls',calls,'offsets_checked',offsets,'residues',sorted(residues),'fixture_sha256',digest.hexdigest())
~~~

Observed output:

~~~text
exhaustive_strings 5461 split_pairs 36409 valid_docs 633 partition_layouts 13293 direct_state_checks 73444 C_calls 73444 offsets_checked 182560 residues [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15] fixture_sha256 336293a2682a4d45b753ad9bf3b3e1c2b2d779c9b2fb619ce4299c59e94165b6
0a7d6e8d927f31b298f4804d51b6fa61c89999bb4d738b3a08bab0073ce0e3f5  mask.c
b90d1c716a2294e8e199b0d8e531a5e3a85a97dfc08f6bfbcfd74f4e56f3de01  chunk.c
7fb05d58bf2e4eb354de0fac0d7974171c30a40dcd2589183bc2c4f0c1cd2ffa  test.py
~~~

## Conclusion

Independent chunk summaries parameterized by all incoming lexical states compose in ordered trees without losing offsets or state in the tested control. This extends sequential partition invariance to a compositional representation; does not establish parallel execution speed, production parser safety or native Mojo behavior. For a future Mojo implementation, compare every entry-state row against a scalar oracle, check identity and alternative tree associations, and separately measure summary construction, prefix propagation and output materialization only after exact parity. No canonical benchmark, result, chart or ANALYSIS.md changes.
