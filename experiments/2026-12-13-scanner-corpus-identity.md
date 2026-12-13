# Category D scanner input identity: final-row truncation control (2026-12-13)

## Question

Does agreement of the scanner's five-component length checksum across timing scopes establish that the generated input is complete and identical? This is one focused correctness/methodology experiment supporting the unresolved ARM64 scanner work in CONTRIBUTING.md, not a performance comparison. The canonical regional CPU-clock/codegen experiment still requires a native ARM64 Mojo toolchain; local Linux x86_64 has neither Mojo nor Pixi. Instead test the existing C reference on a controlled input mutation, independent of timing noise, and inspect the corresponding Mojo source. No new harness patch.

## Method and evidence

Baseline main 26d97ae6fb8475e93ba83763dbe63436270783b6. Exact C reference `experiments/csvagg_scan_scope/csvagg_scan_scope.c`, local git blob matched repository SHA d8adce099268c87506c02c4d21b4d41ff1949dcd. Clang 17.0.0 (10999b6d034fe318f3d56c83bddb6572593a8bb0), Linux x86_64, Python 3.13.5, compile `clang -O3 -Wall -Wextra -Werror scanner.c -o scanner`. Local binary SHA256 86cd479072554d3f9aaad155c73f3e2abd595052623252d58cc54e9c83bc87e3.

The generator `benchmarks/csvagg/prepare_data.py` explicitly writes LF-terminated records with csv.writer; the scanner is deliberately a delimiter-length scanner for that restricted generated corpus, not a validating general CSV parser. Preserve header and first row, enumerate every prefix (0–13 bytes) of the second row. Two runs per prefix, one each of existing full/scan timing scopes, 28 successful executions. Independent Python csv.reader oracle for the complete input: 2:2:9:2:6. Exact byte comparison and SHA256 identify the intended fixture (dc0917b6677d9de9d25771c73ba34ba27ac52bd76d60bd6780904f352b653e9f). No runtime timing conclusions; no need for repeated timing trials.

| Retained bytes of second row | Both C scopes' checksum | Complete-input checksum match? |
|---:|---|---|
| 0 | 1:1:5:1:3 | no |
| 1–2 | 2:2:5:1:3 | no |
| 3 | 2:2:6:1:3 | no |
| 4 | 2:2:7:1:3 | no |
| 5 | 2:2:8:1:3 | no |
| 6–7 | 2:2:9:1:3 | no |
| 8–9 | 2:2:9:2:3 | no |
| 10 | 2:2:9:2:4 | no |
| 11 | 2:2:9:2:5 | no |
| 12 (missing final LF) | 2:2:9:2:6 | yes |
| 13 (complete) | 2:2:9:2:6 | yes |

All 14 pairs agree; all 13 truncated cases returned success in both scopes, including incomplete final rows. The missing-final-LF case also matches the independent complete-input checksum. A CSV reader may legitimately permit absent terminal LF; the issue here is identity with the **specified generator bytes**, not RFC validity. The source of `experiments/csvagg_scan_access/csvagg_scan_access.mojo` has analogous delimiter scans and unconditional index increments; this is source inspection only, not verification that the Mojo executable behaves identically. No new assembly necessary for this input-identity experiment.

## Reproduction

At the pinned baseline, copy the C file to an isolated temporary directory as scanner.c, then compile with the above flags. Save and run the following in that directory:

~~~python
import csv, hashlib, io, pathlib, subprocess
header=b'order_id,category,quantity,price_cents\n'
row1=b'1,books,2,123\n'
row2=b'2,toys,3,456\n'
expected=header+row1+row2
rows=list(csv.reader(io.StringIO(expected.decode('ascii'))))[1:]
oracle=':'.join(map(str,[len(rows)]+[sum(len(r[i]) for r in rows) for i in range(4)]))
assert oracle=='2:2:9:2:6'
print('expected',oracle,'sha256',hashlib.sha256(expected).hexdigest())
for n in range(len(row2)+1):
    data=header+row1+row2[:n]
    pathlib.Path('fixture.csv').write_bytes(data)
    outputs=[]
    for scope in ('full','scan'):
        p=subprocess.run(['./scanner','--scope',scope,'--csv','fixture.csv'],
                         capture_output=True,text=True,check=True)
        matches=[line.removeprefix('CHECKSUM: ') for line in p.stdout.splitlines()
                 if line.startswith('CHECKSUM: ')]
        assert len(matches)==1
        outputs.append(matches[0])
    assert outputs[0]==outputs[1]
    print(n,repr(row2[:n]),outputs[0],
          'oracle-match' if outputs[0]==oracle else 'different',
          'exact-input' if data==expected else 'truncated')
~~~

## Conclusion and limits

Cross-variant/scoping checksum agreement is necessary for the scanner diagnostic, but cannot establish input identity or completeness. Even an expected length checksum does not detect all byte changes (demonstrated for terminal LF). When running the actual ARM64 region-clock follow-up, independently record/check corpus byte length and a trusted generated corpus digest before timing, plus expected scanner checksum. Hashing belongs outside the timed region; if regeneration is intentional record generator version/seed and digest. Do not add CSV validation into only one timed variant. No evidence that the historical 10M-row corpus was truncated, no native Mojo measurement, no new root-cause finding on ARM64, and no reason to change canonical results, scanner code, charts or ANALYSIS.md. This note records a distinct input-identity control, not a repeat of earlier timing or stdout protocol gates.
