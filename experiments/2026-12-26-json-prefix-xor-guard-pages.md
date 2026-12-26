# 2026-12-26 — Category E: prefix-XOR scanner guard-page verification

## Question and scope
Does the unchanged Dec 21 C/SSE2 mask_index safely handle exact-length input and exact-capacity output at protected page boundaries while retaining ordered structural offsets? Dec 21 explicitly left this untested. Canonical CONTRIBUTING.md/ANALYSIS.md ARM64 scanner region/codegen work remains higher priority but this host is x86_64 without Mojo or Pixi. Main after radar/index: 7fc7af5140f343693756f4adb027e92c53f156b0. This is one correctness/methodology experiment, not a performance measurement or native Mojo result.

## Evidence
- Copied the C block from experiments/2026-12-21-json-prefix-xor-mask-filter.md exactly; SHA256 0a7d6e8d927f31b298f4804d51b6fa61c89999bb4d738b3a08bab0073ce0e3f5 matches the Dec 21 recorded source hash.
- Linux x86_64 AMD EPYC 9V74, Clang 17.0.0 (10999b6d034fe318f3d56c83bddb6572593a8bb0), Python 3.13.5, page 4096 bytes, size_t 8. Compiled -O3 -msse2 -Wall -Wextra -Werror. Assembly shows movdqu, pcmpeqb, pmovmskb.
- 3,954 unique valid JSON byte documents validated with json.loads, plus one zero-length scanner-only no-op (not JSON). Independent regex token oracle provides exact ordered punctuation offsets excluding strings. Every input length modulo 16 covered; includes lengths near 4KiB and 8KiB, runs of backslashes, escaped quotes and punctuation.
- 15,820 calls: each fixture placed at both left and right guard boundaries; exact-capacity output at both left and right boundaries. Input pages read-only. Verify entire writable output mapping outside expected offsets unchanged (0xa5 canaries); zero-output inputs pass inaccessible output address. Zero-length right input also inaccessible. Every call returned the expected count and bytes; no signal or assertion. 19,536 expected offsets across fixtures per placement, 78,144 across four placements.
- Fixture digest (ordered length-prefixed bytes): eeb232d086bc3a0c34dfe426949c103717e79b2bbbbb0cd2abc2c60c9974b4cd. Local guard.py SHA256 4d531fdb2910b2346890af6fcd93bbbe1a5bb4b09d484d0595ffef5c75f6df98.

## Reproduction
Save the C block from Dec 21 as mask.c and the following as guard.py in a temporary directory. Run without Python -O:
~~~sh
sha256sum mask.c guard.py
clang -O3 -msse2 -Wall -Wextra -Werror -shared -fPIC mask.c -o mask.so
clang -O3 -msse2 -S mask.c -o mask.s
python guard.py
~~~

~~~python
import ctypes as C, hashlib, json, mmap, os, re, struct
from pathlib import Path
P=os.sysconf('SC_PAGE_SIZE'); N=4*P
lib=C.CDLL(str(Path(__file__).resolve().with_name('mask.so')))
f=lib.mask_index; f.argtypes=[C.c_void_p,C.c_size_t,C.c_void_p]; f.restype=C.c_size_t
libc=C.CDLL(None,use_errno=True); prot=libc.mprotect; prot.argtypes=[C.c_void_p,C.c_size_t,C.c_int]; prot.restype=C.c_int
class Guard:
    def __init__(self):
        self.m=mmap.mmap(-1,N,prot=mmap.PROT_READ|mmap.PROT_WRITE)
        self.base=C.addressof(C.c_char.from_buffer(self.m)); self.lo=self.base+P; self.hi=self.base+3*P
        self.set(self.base,P,0); self.set(self.hi,P,0)
    def set(self,p,n,perm):
        if prot(p,n,perm)!=0: raise OSError(C.get_errno(),'mprotect')
    def place(self,raw,side):
        self.set(self.lo,2*P,3); C.memset(self.lo,0xa5,2*P)
        assert len(raw)<=2*P
        pos=self.lo if side=='left' else self.hi-len(raw)
        if raw: C.memmove(pos,raw,len(raw))
        return pos
    def verify(self,p,expected):
        assert C.string_at(p,len(expected))==expected
        assert C.string_at(self.lo,p-self.lo)==b'\xa5'*(p-self.lo)
        end=p+len(expected); assert C.string_at(end,self.hi-end)==b'\xa5'*(self.hi-end)
    def close(self): self.m.close()
pat=re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\]:,]',re.S)
fixtures=[]
for n in range(1,257):
    fixtures.append(b'0'+b' '*(n-1))
    if n>=2: fixtures.append(b'"'+b'a'*(n-2)+b'"')
    if n>=4: fixtures.append(b'[0]'+b' '*(n-3))
for a in range(32):
    for n in range(33):
        for suffix in ['"x,{}','x[]','']:
            fixtures.append(json.dumps(['a'*a+'\\'*n+suffix,{'x':0}],ensure_ascii=False,separators=(',',':')).encode())
for n in (P-17,P-16,P-15,P-1,P,P+1,P+15,P+16,P+17,2*P-1,2*P):
    fixtures.extend((b'[0]'+b' '*(n-3),b'"'+b'a'*(n-2)+b'"'))
# Empty input is a scanner-only no-op, not a valid JSON document.
fixtures=list(dict.fromkeys(fixtures)); fixtures.append(b'')
ig=Guard(); og=Guard(); digest=hashlib.sha256(); offsets=calls=0; tails=set(); size_t=C.sizeof(C.c_size_t)
for raw in fixtures:
    if raw: json.loads(raw)
    exp=[m.start() for m in pat.finditer(raw) if m.group()[0]!=34]
    expected=b''.join(i.to_bytes(size_t,byteorder=os.sys.byteorder) for i in exp)
    digest.update(struct.pack('<Q',len(raw))+raw); offsets+=len(exp); tails.add(len(raw)%16)
    for side in ('left','right'):
        inp=ig.place(raw,side); ig.set(ig.lo,2*P,1)
        for out_side in ('left','right'):
            out=og.place(b'\xa5'*len(expected),out_side)
            if not expected: out=og.hi # inaccessible address, zero output contract
            assert f(inp,len(raw),out)==len(exp)
            og.verify(out,expected); calls+=1
        ig.verify(inp,raw)
ig.close(); og.close()
print('unique_valid',len(fixtures)-1,'empty_noop',1,'calls',calls,'offsets_per_placement',offsets,'tail_residues',sorted(tails),'fixture_sha256',digest.hexdigest(),'page_bytes',P,'size_t',size_t)
~~~

Observed output:
~~~text
unique_valid 3954 empty_noop 1 calls 15820 offsets_per_placement 19536 tail_residues [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15] fixture_sha256 eeb232d086bc3a0c34dfe426949c103717e79b2bbbbb0cd2abc2c60c9974b4cd page_bytes 4096 size_t 8
~~~

## Conclusion
No boundary failure observed under this exact C/SSE2 compiler/host/fixture contract. This closes the specified Dec 21 guard-page evidence gap for the control implementation only. Guard pages catch accesses crossing protected boundaries, read-only input detects writes, and output canaries detect changed bytes within the writable mapping; this does not prove absence of all intra-page reads or transient writes, arbitrary malformed inputs, arbitrary alignment or insufficient output capacity. The function has no capacity argument, requires sufficient output space, and does not validate JSON. Rerun on each port and compiler/ISA change. Native Mojo and ARM64 remain open; no timing, canonical benchmark change, chart or ANALYSIS.md update.
