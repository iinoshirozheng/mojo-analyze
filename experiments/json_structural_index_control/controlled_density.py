import ctypes as C, hashlib, json, os, random, re, statistics as S, time
from pathlib import Path
cpu=min(os.sched_getaffinity(0)); os.sched_setaffinity(0,{cpu})
lib=C.CDLL(str(Path(__file__).resolve().with_name('index.so')))
funcs=[lib.scalar_index,lib.index16]
for f in funcs:
    f.argtypes=[C.c_char_p,C.c_size_t,C.POINTER(C.c_size_t)]; f.restype=C.c_size_t
pat=re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\]:,]',re.S)
levels=(0,16,32,48,64)
# Same 64-byte string slots; nested random permutation per slot, shared across levels.
rng=random.Random(20261220)
slots=[]
for i in range(8192):
    order=list(range(64)); rng.shuffle(order); slots.append(order)
corpora=[]; reference=None
for count in levels:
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
    events=sum(x in b'"\\{}[]:,' for x in b)
    corpora.append((count,b,events))
out=(C.c_size_t*len(reference))()
results=[[[],[]] for _ in levels]
for count,b,events in corpora:
    for f in funcs:
        for _ in range(4):
            assert f(b,len(b),out)==len(reference) and list(out)==reference
# Rotate corpus order deterministically and alternate variant order in every paired trial.
rng=random.Random(1912)
for trial in range(15):
    order=list(range(len(levels))); rng.shuffle(order)
    for i in order:
        _,b,_=corpora[i]
        for j in ([0,1] if trial%2==0 else [1,0]):
            f=funcs[j]; start=time.perf_counter_ns()
            for _ in range(12): got=f(b,len(b),out)
            ms=(time.perf_counter_ns()-start)/12/1e6
            assert got==len(reference) and list(out)==reference
            results[i][j].append(ms)
print('cpu',cpu,'bytes',len(corpora[0][1]),'offsets',len(reference),'paired_trials',15,'calls_per_trial',12)
for i,(count,b,events) in enumerate(corpora):
    a,z=results[i]; print(count,events,hashlib.sha256(b).hexdigest(),f'{S.median(a):.6f}',f'{S.median(z):.6f}',f'{S.median(a)/S.median(z):.4f}')
    print('scalar',','.join(f'{x:.6f}' for x in a)); print('sse2',','.join(f'{x:.6f}' for x in z))
