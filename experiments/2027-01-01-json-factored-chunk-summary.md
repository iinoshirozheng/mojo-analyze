# 2027-01-01 — Category E: factored lexical chunk summaries

## Question and scope

Can a chunk's four incoming lexical-state rows (Dec 30 experiment) be represented using only one baseline scan, two punctuation bitsets and constant-size transition metadata, and still compose without rescanning bytes? This is a Python executable algorithm/control experiment, not a native Mojo implementation, SSE2 replication or performance measurement.

Parent main after today's radar: 13994c67c527b5f4fdbad314d1ef88457961f2bf. Reviewed CONTRIBUTING.md, ANALYSIS.md, recent commit and experiment inventory, Dec 30 four-row composition experiment and the current radar. Canonical Category D ARM64 Span/Pointer/C region CPU clock hypothesis remains higher priority, but this host is Linux x86-64 (Intel Xeon Platinum 8573C), with neither mojo nor pixi on PATH; chose the next research candidate rather than assert ARM64 results. This extends, rather than reruns, the Dec 30 four-state composition question.

## Representation and rationale

Let P contain all structural punctuation positions (even in strings), M contain the selected positions from initial state (0,0), q/s be baseline final inside-string and slash parity, and f be the position of the first non-backslash byte (n if none) with a flag indicating whether that byte is a quote.

Changing the incoming inside-string bit complements the selected punctuation within P. Changing incoming slash parity changes the escape status only of the first non-backslash byte; if that byte is a quote, it flips lexical state for the suffix and complements punctuation selection there. After that first non-backslash byte, slash parity is independent of the incoming carry. If all bytes are backslashes (including empty input), final slash parity retains dependence on the incoming carry. Thus all four rows can be reconstructed from one baseline scan; offsets are bit positions, not four separately materialized lists.

To compose A then B, concatenate their punctuation bitsets by shifting B by A's byte length. The baseline result of B is selected with A's final state. Preserve A's first non-backslash descriptor unless A consists entirely of backslashes, in which case translate B's descriptor. No bytes are needed after constructing either summary. Empty is identity. This assumes the same lexical transition as Dec 30 (not JSON validity); ordered tree shape can change but chunk order cannot. The model has two bitsets of n logical bits and constant-size metadata, not constant total storage; Python integers may allocate/copy and sparse offset arrays may be smaller than dense bitsets. A real native implementation needs fixed-width words, overflow checks and a measured materialization strategy.

## Reproduction

Save the exact block below as compact.py (including final newline), then run with Python 3.13.5, without -O. The independent reference visits bytes and accumulates ordered offsets separately for each incoming state. Valid complete JSON also uses a regex token oracle after json.loads validation.

~~~python
import itertools, json, random, re, hashlib, struct
from dataclasses import dataclass
from functools import lru_cache

# Independent reference: direct ordered offsets and final state for any input state.
def oracle(b, inside, slash):
    offsets=[]
    for j,x in enumerate(b):
        if x==34 and not slash: inside ^= 1
        if x in b'{}[]:,' and not inside: offsets.append(j)
        slash = 1-slash if x==92 else 0
    return inside,slash,tuple(offsets)

@dataclass(frozen=True)
class Summary:
    n:int
    punct:int      # all punctuation, regardless of lexical state
    outside:int    # selected punctuation for initial state (0,0)
    quote:int      # final in_string for (0,0)
    slash:int      # final slash carry for (0,0)
    first:int      # first non-backslash byte; n if all backslashes
    first_quote:bool
    def row(self, inside, carry):
        delta=carry and self.first_quote
        selected=self.outside
        if delta:
            selected ^= self.punct & ~((1<<self.first)-1)
        if inside: selected ^= self.punct
        return inside^self.quote^int(delta), self.slash^(carry if self.first==self.n else 0), selected

@lru_cache(maxsize=65536)
def build(b):
    n=len(b); punct=outside=quote=slash=0; first=n; first_quote=False
    for j,x in enumerate(b):
        if x!=92 and first==n: first=j; first_quote=(x==34)
        if x==34 and slash==0: quote ^= 1
        if x in b'{}[]:,':
            punct |= 1<<j
            if quote==0: outside |= 1<<j
        slash = slash^1 if x==92 else 0
    return Summary(n,punct,outside,quote,slash,first,first_quote)

def compose(a,b):
    q,s,mask=b.row(a.quote,a.slash)
    first,fq=(a.first,a.first_quote) if a.first<a.n else (a.n+b.first,b.first_quote)
    return Summary(a.n+b.n,a.punct|(b.punct<<a.n),a.outside|(mask<<a.n),q,s,first,fq)

def offsets(mask):
    out=[]
    while mask:
        x=mask & -mask; out.append(x.bit_length()-1); mask ^= x
    return tuple(out)

states=tuple(itertools.product(range(2), repeat=2))
checks=positions=pairs=layouts=0
residues=set()
def check(b):
    global checks,positions
    a=build(b); residues.add(len(b)%16)
    for i,s in states:
        q,c,m=a.row(i,s); got=(q,c,offsets(m)); exp=oracle(b,i,s)
        assert got==exp,(b,i,s,got,exp)
        checks+=1; positions+=len(got[2])
    return a

def fold(xs):
    if not xs:return build(b'')
    if len(xs)==1:return xs[0]
    h=len(xs)//2;return compose(fold(xs[:h]),fold(xs[h:]))

for n in range(8):
    for xs in itertools.product(b'a"\\,',repeat=n):
        b=bytes(xs); target=check(b)
        for j in range(n+1):
            assert compose(build(b[:j]),build(b[j:]))==target
            pairs+=1
rng=random.Random(20270101); docs=[]
for a in range(16):
    for n in range(33):
        docs.append(json.dumps(['a'*a+'\\'*n+'"{},[]é',{'x':n}],ensure_ascii=False,separators=(',',':')).encode())
for n in range(150):
    s=''.join(rng.choice('a"\\,:[]{}é\n') for _ in range(n))
    docs.append(json.dumps([s,{'z':[n,True,None]}],ensure_ascii=False,separators=(',',':')).encode())
docs.extend([b'0',b'[]',b'{}',b'""',b' [0] '+b' '*4096]);docs=list(dict.fromkeys(docs))
pat=re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\]:,]',re.S)
digest=hashlib.sha256()
for b in docs:
    json.loads(b);digest.update(struct.pack('<Q',len(b))+b);target=check(b)
    assert (target.quote,target.slash,offsets(target.outside))==(0,0,tuple(m.start() for m in pat.finditer(b) if m.group()[0]!=34))
    ps=[[b],[b'',b,b'']]
    for w in (1,2,3,7,15,16,17,31,32,33,64):ps.append([b[j:j+w] for j in range(0,len(b),w)])
    for _ in range(8):
        parts=[];j=0
        while j<len(b):
            k=rng.randint(1,35);parts.extend([b'',b[j:j+k]]);j+=k
        ps.append(parts)
    for parts in ps:
        xs=[build(c) for c in parts];left=right=build(b'')
        for x in xs:left=compose(left,x)
        for x in reversed(xs):right=compose(x,right)
        assert left==right==fold(xs)==target
        layouts+=1
# Explicit arbitrary bytes and long leading/all-backslash runs, including all tail residues.
for n in range(257):
    for end in (b'',b'"{},',b'a"{},',b',"{}',bytes(range(256))):
        b=b'\\'*n+end; target=check(b)
        for j in (0,n//2,n,len(b)):
            assert compose(build(b[:j]),build(b[j:]))==target;pairs+=1
print('exhaustive_fragments',sum(4**n for n in range(8)),'split_pairs',pairs,'valid_docs',len(docs),'partition_layouts',layouts,'row_checks',checks,'offsets_checked',positions,'residues',sorted(residues),'fixture_sha256',digest.hexdigest())
~~~

~~~sh
python3 compact.py
sha256sum compact.py
~~~

Observed actual output (local Python, exit 0):

~~~text
exhaustive_fragments 21845 split_pairs 172621 valid_docs 683 partition_layouts 14343 row_checks 95252 offsets_checked 107588 residues [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15] fixture_sha256 83f87686a987dfc53846b52bce6edc4a5474a10dfa5c5f08dd38d7957fa59c46
0496926a1f35ef7d9b6c8088425f2ca007f6f9bfb27495a1cc9ae6ce70ef2d03  compact.py
~~~

## Conclusion

The one-baseline factored summary reconstructed every tested row exactly and matched direct construction under all tested ordered compositions, including empty chunks, long slash prefixes, arbitrary bytes and all 16 length residues. Counts are assertions/fixtures, not timings or independent samples. This removes the algorithmic necessity for four baseline scans, not evidence of a 4x speedup. Python unbounded integers avoid fixed-width overflow and are not equivalent to a native vector implementation; no SIMD assembly inspected because this is a representation-level oracle, no native Mojo or multithreaded execution, no full JSON grammar validation, no memory-use claim. Reverify fixed-width boundary masks, offset overflow, output capacity and byte-identical offsets when porting; benchmark build, merge and materialization separately. No canonical results, code, charts or ANALYSIS.md changed.
