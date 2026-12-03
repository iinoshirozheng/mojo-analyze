#!/usr/bin/env python3
"""End-to-end finite-positive wall-time gate; synthetic protocol, not performance."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

runner = Path(sys.argv[1]).resolve()
fixed = sys.argv[2] == 'fixed'
with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    for name, token, valid in [('normal', '0.25', True), ('small', '1e-9', True), ('negative', '-0.25', False), ('zero', '0', False), ('negative_zero', '-0.0', False), ('nan', 'NaN', False), ('inf', 'Infinity', False), ('negative_inf', '-Infinity', False), ('overflow', '1e309', False)]:
        stub = root / 'fixture'
        stub.write_text('#!/bin/sh\nprintf "%s\\n" "TIME_SECONDS: '+token+'" "CHECKSUM: 42"\n')
        stub.chmod(0o755)
        target = root / name
        target.mkdir()
        output = target / 'csvagg-scan-cputime-fixture.json'
        sentinel = b'previous result\n'
        output.write_bytes(sentinel)
        proc = subprocess.run([sys.executable, str(runner), '--arch', 'fixture', '--mojo12', str(stub), '--cbin', str(stub), '--out-dir', str(target), '--warmup', '1', '--trials', '2'], capture_output=True, text=True)
        if valid:
            assert proc.returncode == 0, proc.stderr
            data = json.loads(output.read_text())
            assert data['checksum'] == '42'
            assert len(data['variants']) == 3
            assert all(v['wall']['trials'] == [float(token)] * 2 for v in data['variants'].values())
        elif fixed:
            assert proc.returncode != 0 and 'invalid TIME_SECONDS' in proc.stderr, proc.stderr
            assert output.read_bytes() == sentinel
        elif proc.returncode == 0:
            assert output.read_bytes() != sentinel
            data = json.loads(output.read_text())
            assert data['checksum'] == '42'
        else:
            assert output.read_bytes() == sentinel
        print(name, 'published' if proc.returncode == 0 else 'rejected', '(valid)' if valid else '(invalid)')
