# 2026-12-29 — Category E: prefix-XOR scanner chunk partition invariance

## Question and scope

Can the Dec 21 C/SSE2 structural mask scanner preserve exact absolute punctuation offsets and lexical state when valid JSON is supplied in arbitrary sequential chunks, including empty chunks and splits inside UTF-8 and escaped quote/backslash sequences? This is a new streaming composition test, not a repetition of Dec 26 guard-page verification. Canonical Category D native ARM64 scanner region-clock/codegen investigation remains the first priority in CONTRIBUTING.md and ANALYSIS.md, but current host is x86_64 and neither Mojo nor Pixi is installed. Main after radar/index: 2b63ae7cfdf6413b3af88bf25670d9bdebd84501.

The sole change to the Dec 21 control is making its existing two lexical state bits (inside string and odd trailing backslash parity) and absolute byte base explicit across calls. No changes to canonical benchmarks, timings or ANALYSIS.md. No Mojo execution or performance claim.

## Evidence

- Original C block copied from experiments/2026-12-21-json-prefix-xor-mask-filter.md; SHA256 0a7d6e8d927f31b298f4804d51b6fa61c89999bb4d738b3a08bab0073ce0e3f5 matches prior note.
- Linux x86_64 AMD EPYC 9V74; Clang 17.0.0 (10999b6d034fe318f3d56c83bddb6572593a8bb0), Python 3.13.5. Compiled -O3 -msse2 -Wall -Wextra -Werror. Assembly inspection confirms movdqu, pcmpeqb and pmovmskb in the streaming implementation.
- 633 distinct valid JSON byte documents (json.loads), 58,372 partitions, 292,559 chunk calls, 378,482 expected absolute offsets across partitions. Every partition and every intermediate state agreed. Every chunk length residue modulo 16 exercised. All two-way split positions including zero/end, explicit empty chunks, eleven fixed widths and eight seeded random partitions per fixture.
- Independent regex token oracle verifies exact ordered structural offsets (not just count or checksum); independent scalar byte-state oracle verifies both lexical bits and base after each chunk; unchanged one-shot C scanner also agrees for every document.
- No timings. Valid JSON only; this does not establish malformed input handling, output capacity validation, integer overflow, concurrent chunk merging, buffer ownership, native Mojo or ARM64 behavior.

## Reproduction

Save the C block from Dec 21 as mask.c in a temporary directory. Generate the streaming variant with this exact script (the original file includes its trailing newline):

~~~python
from pathlib import Path
s=Path('mask.c').read_text()
s=s.replace('size_t mask_index(const unsigned char *s, size_t n, size_t *out) {','typedef struct { size_t base; unsigned in, carry; } State;\nsize_t chunk_index(const unsigned char *s, size_t n, size_t *out, State *st) {').replace('unsigned in=0, carry=0;', 'unsigned in=st->in, carry=st->carry;').replace('out[k++]=b+j;', 'out[k++]=st->base+b+j;').replace('    return k;', '    st->base+=n; st->in=in; st->carry=carry;\n    return k;')
Path('chunk.c').write_text(s)
~~~

~~~sh
clang -O3 -msse2 -Wall -Wextra -Werror -shared -fPIC mask.c chunk.c -o index.so
clang -O3 -msse2 -S chunk.c -o chunk.s
python test.py
sha256sum mask.c chunk.c test.py
~~~

Save the following as test.py; run without Python -O.

~~~python
import ctypes as C, hashlib, json, random, re, struct
from pathlib import Path
lib=C.CDLL(str(Path(__file__).with_name('index.so')))
class State(C.Structure):
    _fields_=[('base',C.c_size_t),('inside',C.c_uint),('carry',C.c_uint)]
whole=lib.mask_index; whole.argtypes=[C.c_char_p,C.c_size_t,C.POINTER(C.c_size_t)]; whole.restype=C.c_size_t
chunk=lib.chunk_index; chunk.argtypes=whole.argtypes+[C.POINTER(State)]; chunk.restype=C.c_size_t
pat=re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\]:,]',re.S)
fixtures=[]
for a in range(16):
    for n in range(33):
        fixtures.append(json.dumps(['a'*a+'\\'*n+'"{},[]é',{'x':n}],ensure_ascii=False,separators=(',',':')).encode())
rng=random.Random(1229)
for n in range(100):
    s=''.join(rng.choice('a"\\,:[]{}é\n') for _ in range(n))
    fixtures.append(json.dumps([s,{'z':[n,True,None]}],ensure_ascii=False,separators=(',',':')).encode())
fixtures.extend([b'0',b'[]',b'{}',b'""',b' [0] '+b' '*4096])
fixtures=list(dict.fromkeys(fixtures)); digest=hashlib.sha256(); runs=calls=offsets=0; tails=set()
for b in fixtures:
    json.loads(b); digest.update(struct.pack('<Q',len(b))+b)
    expected=[m.start() for m in pat.finditer(b) if m.group()[0]!=34]
    out=(C.c_size_t*max(1,len(b)))()
    assert whole(b,len(b),out)==len(expected) and list(out)[:len(expected)]==expected
    # Independent byte-state oracle at every possible prefix.
    states=[(0,0)]; inside=slash=0
    for x in b:
        if x==34 and not slash: inside^=1
        slash=(slash^1) if x==92 else 0
        states.append((inside,slash))
    assert states[-1]==(0,0)
    def check(parts):
        global runs,calls,offsets
        st=State(0,0,0); pos=0; got=[]
        for size in parts:
            raw=b[pos:pos+size]; k=chunk(raw,len(raw),out,C.byref(st)); calls+=1
            exp=[x for x in expected if pos<=x<pos+size]
            assert k==len(exp) and list(out)[:k]==exp
            got.extend(list(out)[:k]); pos+=size
            assert (st.base,st.inside,st.carry)==(pos,*states[pos]); tails.add(size%16)
        assert pos==len(b) and got==expected
        runs+=1; offsets+=len(expected)
    for split in range(len(b)+1): check([split,0,len(b)-split])
    for width in (1,2,3,7,15,16,17,31,32,33,64):
        check([min(width,len(b)-p) for p in range(0,len(b),width)])
    for _ in range(8):
        parts=[]; rem=len(b)
        while rem:
            size=min(rem,rng.randint(1,35)); parts.extend([0,size]); rem-=size
        check(parts)
print('fixtures',len(fixtures),'partitions',runs,'chunk_calls',calls,'offsets',offsets,'tail_residues',sorted(tails),'fixture_sha256',digest.hexdigest())
~~~

Observed output:
~~~text
fixtures 633 partitions 58372 chunk_calls 292559 offsets 378482 tail_residues [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15] fixture_sha256 1ccd1c524eeef8f3f74b70d501c33f8285b601559a535709b07469507fdd31d6
0a7d6e8d927f31b298f4804d51b6fa61c89999bb4d738b3a08bab0073ce0e3f5  mask.c
b90d1c716a2294e8e199b0d8e531a5e3a85a97dfc08f6bfbcfd74f4e56f3de01  chunk.c
89da759c4cd57012a7b959252207d7c6ae548496f291116dcc161cde95fdfe52  test.py
~~~

## Conclusion

Explicit lexical state and absolute offset were sufficient for sequential partition invariance in this tested control. For a streaming Mojo port, independently verify intermediate state and ordered offsets over partition matrices (especially empty chunks and splits through backslash runs), not just final checksum. This is finite empirical evidence, not a proof for every input. A parallel prefix composition algorithm is a separate untested hypothesis. Rerun on the actual Mojo port and each ISA/compiler change.
