#!/usr/bin/env python3
"""Functional preflight regression; no native timing claim."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

runner = Path(sys.argv[1]).resolve()
mode = sys.argv[2]
assert mode in ('original', 'fixed')
for warmup, trials in [(0, 1), (1, 2), (-1, 2), (0, 0), (0, -1)]:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        counter = root / 'calls'
        child = root / 'fixture'
        child.write_text('#!/usr/bin/env python3\n'
                         'import os\n'
                         'with open(os.environ["COUNT_FILE"], "a") as f: f.write("x\\n")\n'
                         'print("TIME_SECONDS: 0.25")\n'
                         'print("CHECKSUM: 42")\n')
        child.chmod(0o755)
        out = root / 'csvagg-scan-cputime-test.json'
        out.write_bytes(b'sentinel\n')
        p = subprocess.run([sys.executable, str(runner), '--arch', 'test',
                            '--mojo12', str(child), '--cbin', str(child),
                            '--out-dir', str(root), '--warmup', str(warmup),
                            '--trials', str(trials)], capture_output=True, text=True,
                           env={**os.environ, 'COUNT_FILE': str(counter)})
        calls = len(counter.read_text().splitlines()) if counter.exists() else 0
        valid = warmup >= 0 and trials > 0
        if valid or (mode == 'original' and trials > 0):
            assert p.returncode == 0, p.stderr
            data = json.loads(out.read_text())
            assert data['checksum'] == '42' and data['warmup'] == warmup
            assert data['trials'] == trials and len(data['variants']) == 3
            assert all(v['wall']['trials'] == [0.25]*trials for v in data['variants'].values())
            assert calls == 3*(1+max(0,warmup)+trials)
            result = 'published'
        else:
            assert out.read_bytes() == b'sentinel\n'
            if mode == 'fixed':
                assert p.returncode == 2 and calls == 0, (p.stderr, calls)
                assert ('--warmup must be nonnegative' if warmup < 0 else '--trials must be positive') in p.stderr
            else:
                assert p.returncode != 0 and calls == 3
                assert 'StatisticsError' in p.stderr
            result = 'rejected'
        print(mode, warmup, trials, result, calls)
