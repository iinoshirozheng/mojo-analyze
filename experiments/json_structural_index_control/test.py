import ctypes as c, itertools, json, random, re
p=c.CDLL('./probe.so'); f=p.index16
f.argtypes=[c.c_char_p,c.c_size_t,c.POINTER(c.c_size_t)]; f.restype=c.c_size_t
# Independent lexical oracle: consume entire valid string tokens, not per-byte quote parity.
pat=re.compile(rb'"(?:[^"\\]|\\.)*"|[{}\[\]:,]')
def check(b):
    json.loads(b)
    want=[m.start() for m in pat.finditer(b) if len(m.group())==1]
    # Vary JSON token offsets across block boundaries via string lengths.
    out=(c.c_size_t*len(b))(); n=f(b,len(b),out)
    assert list(out[:n])==want, (b,list(out[:n]),want)
    return n
cases=offsets=0
for l in range(6):
    for chars in itertools.product('a\\"{},[]:',repeat=l):
        value=''.join(chars)
        b=json.dumps({'x':value,'y':[1,{'z':value}]},separators=(',',':')).encode()
        offsets+=check(b); cases+=1
for pad in range(32):
    for run in range(1,35):
        for suffix in ['"', 'a', '}', '\\', 'é']:
            b=json.dumps(['a'*pad+'\\'*run+suffix,{'x':1}],ensure_ascii=False).encode()
            offsets+=check(b); cases+=1
rng=random.Random(20261215)
for _ in range(2000):
    s=''.join(rng.choices('a\\"{},[]:é\n\t',k=rng.randrange(100)))
    b=json.dumps([{'a':s,'b':[s,None,True,-42]},s],ensure_ascii=bool(rng.randrange(2))).encode()
    offsets+=check(b); cases+=1
print(cases, offsets)
