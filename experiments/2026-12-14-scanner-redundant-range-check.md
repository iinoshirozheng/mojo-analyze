# 2026-12-14 — redundant scanner range check: Clang cross-target control

## Question

Can LLVM-based C compilation eliminate a repeated range check already implied by the scanner loop guard on both x86-64 and AArch64? This is a focused control for the unresolved Category D checked-Span question in CONTRIBUTING.md, not a measurement of Mojo. Baseline main 0e0004d5f8fe4e37e9729a228a72e4529c3f4b1c. Read the existing C scanner (blob d8adce099268c87506c02c4d21b4d41ff1949dcd) and Mojo span/pointer control (blob eb7a44aae8faf1de5cb531f7eb766a05dafa3819); both guard byte loads with i<n. The synthetic C microkernel isolates one delimiter scan with unsigned size_t indexes (canonical scanner uses signed indexes), not the entire CSV scanner.

## Method

Local Linux x86_64, Clang 17.0.0 (LLVM commit 10999b6d034fe318f3d56c83bddb6572593a8bb0), no Mojo, Pixi, native AArch64 or qemu. Compile freestanding source to both targets without target libc; native x86-64 shared library exercised via ctypes. Compare optimized assembly after stripping function-local label IDs, comments and alignment directives. A stricter n-1 range check is a non-redundant negative control and should retain a trap. No wall-clock measurements or performance claim.

Save as probe.c:

~~~c
typedef __SIZE_TYPE__ size_t;
typedef unsigned char u8;
#define SCAN(NAME, CHECK) \
__attribute__((noinline)) size_t NAME(const u8 *data, size_t n, size_t i, u8 delim) { \
    while (i < n) { \
        CHECK; \
        if (data[i] == delim) break; \
        ++i; \
    } \
    return i; \
}
SCAN(scan_guarded, (void)0)
SCAN(scan_redundant, if (i >= n) __builtin_trap())
/* The negative control is deliberately not redundant. */
SCAN(scan_short_limit, if (i >= n - 1) __builtin_trap())
~~~

~~~sh
for target in x86_64-linux-gnu aarch64-linux-gnu; do
  clang -target "$target" -O3 -S probe.c -o "$target.s"
done
clang -O3 -shared -fPIC -Wall -Wextra -Werror probe.c -o probe.so
~~~

Independent oracle and assembly checks (run from directory containing probe.so and assembly files):

~~~python
import ctypes, itertools, pathlib, re, subprocess, sys
p = ctypes.CDLL('./probe.so')
fs = [p.scan_guarded, p.scan_redundant]
for f in fs:
    f.argtypes = [ctypes.c_char_p, ctypes.c_size_t, ctypes.c_size_t, ctypes.c_ubyte]
    f.restype = ctypes.c_size_t
cases = 0
for length in range(9):
    for seq in itertools.product(b'a,\n', repeat=length):
        data = bytes(seq)
        for i in range(length + 2):
            for d in (44, 10, 97, 0):
                expected = data.find(bytes([d]), i)
                expected = expected if expected != -1 else max(i, len(data))
                assert all(f(data, len(data), i, d) == expected for f in fs)
                cases += 1
assert cases == 373976
for target, trap in [('x86_64-linux-gnu', 'ud2'), ('aarch64-linux-gnu', 'brk')]:
    s = pathlib.Path(target + '.s').read_text()
    def norm(name):
        body = s.split('\n' + name + ':', 1)[1].split('\n.Lfunc_end', 1)[0]
        out = []
        for line in body.splitlines():
            line = line.split('//')[0].split(' #')[0].strip()
            if not line or line.startswith(('#', '//', '.cfi', '.p2align')):
                continue
            out.append(re.sub(r'\.LBB\d+_', '.LBB_', line))
        return out
    a, b, c = map(norm, ['scan_guarded', 'scan_redundant', 'scan_short_limit'])
    assert a == b and a != c
    assert any(x.startswith(trap) for x in c)
    assert not any(x.startswith(trap) for x in a)
    print(target, len(a), len(c))
# Native negative control (Linux SIGILL expected); disable core dumps if desired.
script = """import ctypes
p=ctypes.CDLL('./probe.so')
f=p.scan_short_limit
f.argtypes=[ctypes.c_char_p,ctypes.c_size_t,ctypes.c_size_t,ctypes.c_ubyte]
f.restype=ctypes.c_size_t
f(b'a',1,0,44)
"""
assert subprocess.run([sys.executable, '-c', script]).returncode == -4
~~~

## Results

- 373,976 independent input/start/delimiter cases, 747,952 native calls across two semantically equivalent variants; every return index matched Python bytes.find plus explicit out-of-range start behavior. No timing.
- x86-64: normalized guarded/redundant bodies identical (12 instruction/label lines); stricter control differs (17 lines), includes ud2, native invocation returned -4 (SIGILL).
- AArch64: normalized guarded/redundant bodies identical (14 instruction/label lines); stricter control differs (19 lines), includes brk. Cross-generated assembly only, not executed.
- Both equivalent bodies retain the original loop limit and byte comparison; the added redundant trap branch disappears. The AArch64 loop contains ldrb/cmp/b.eq/add/cmp/b.ne; x86-64 combines byte memory comparison with cmpb.
- SHA256 observed: probe.c 5d4d676bf2acace9d54de4db983d1aa29dad02ed4a0377a59a68431b882244bd; x86_64-linux-gnu.s b56449c6a4414669a9d4e34b54b010364d58f7fbbebb52c064cfd4469f342904; aarch64-linux-gnu.s 32b3124e5cd88ee146385fab97a955750c5c6dccbf7afedc1c734016be80820c. Hashes depend on source spelling and compiler.

## Conclusion

An explicitly repeated C bounds check need not impose additional machine instructions on either target when the dominating loop condition proves it redundant. This refutes a blanket claim that redundant checks necessarily survive AArch64 lowering, for this isolated C/Clang configuration only. It does not establish that Mojo's Span access has the same IR, proof of lower bound, inlining or error path; cannot explain observed arm64 bimodality, nor establish speed equivalence. The next native experiment remains checked Span vs pointer vs C with pinned toolchain/corpus and region clocks, inspecting whether bounds-check blocks remain in actual Mojo IR/assembly. No canonical benchmark code, results, charts, or ANALYSIS.md changed.
