import ctypes as C
import json, mmap, re, subprocess, sys
from pathlib import Path

P = mmap.PAGESIZE
libc = C.CDLL(None, use_errno=True)
libc.mprotect.argtypes = [C.c_void_p, C.c_size_t, C.c_int]
libc.mprotect.restype = C.c_int
lib = C.CDLL(str(Path(__file__).resolve().with_name('probe.so')))
index16 = lib.index16
index16.argtypes = [C.c_void_p, C.c_size_t, C.c_void_p]
index16.restype = C.c_size_t

def guard(addr):
    if libc.mprotect(addr, P, 0):
        raise OSError(C.get_errno(), 'mprotect')

def arena():
    m = mmap.mmap(-1, 3 * P, prot=mmap.PROT_READ | mmap.PROT_WRITE)
    addr = C.addressof(C.c_char.from_buffer(m))
    guard(addr)
    guard(addr + 2 * P)
    return m, addr + P

def oracle(s):
    json.loads(s)
    return [m.start() for m in re.finditer(rb'"(?:[^"\\]|\\.)*"|[{}\[\]:,]', s) if m.group()[0] != 34]

def fixtures():
    for n in range(2, 258):
        yield b'[]' + b' ' * (n - 2)
    for prefix in range(32):
        for slashes in range(34):
            yield json.dumps({'a':'x'*prefix + '\\'*slashes+'"{,}:', 'b':[1,2]}, separators=(',', ':')).encode()
    for n in range(P-31, P+1):
        yield b'[' + b' '*(n-2) + b']'

if len(sys.argv)>1:
    m, a = arena()
    if sys.argv[1] == 'read':
        C.string_at(a+P, 1)
    else:
        C.memset(a+P, 0, 1)
    raise SystemExit('guard unexpectedly accessible')

for mode in ('read', 'write'):
    r = subprocess.run([sys.executable, __file__, mode], capture_output=True)
    assert r.returncode == -11, (mode, r.returncode, r.stderr)

mi, ai = arena()
mo, ao = arena()
cases = offsets = 0
residues = set()
# Zero length: even inaccessible input/output addresses must not be used.
assert index16(ai+P, 0, ao+P) == 0
for data in fixtures():
    expected = oracle(data)
    n = len(data)
    assert n <= P and len(expected)*C.sizeof(C.c_size_t) <= P
    residues.add(n % 16)
    for start in (ai, ai+P-n):
        C.memmove(start, data, n)
        # Exact expected output capacity, ending immediately before guard.
        out = ao+P-len(expected)*C.sizeof(C.c_size_t)
        k = index16(start,n,out)
        assert k == len(expected), (n,k,len(expected))
        got = list((C.c_size_t*k).from_address(out))
        assert got == expected, (data,got,expected)
        cases += 1
        offsets += k
assert residues == set(range(16))
print(f'cases={cases} offsets={offsets} residues={len(residues)} zero_length=pass guard_negative_controls=2')
