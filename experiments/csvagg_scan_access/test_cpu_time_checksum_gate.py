#!/usr/bin/env python3
"""End-to-end subprocess fixtures; no Mojo compiler or real performance claim."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

runner = Path(sys.argv[1]).resolve()
expect_fixed = sys.argv[2] == 'fixed'
with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    for name, checksum, should_succeed in [('valid', '42', True), ('zero', '0', True), ('empty', '', not expect_fixed), ('whitespace', '   ', not expect_fixed)]:
        stub = root / 'fixture'
        stub.write_text('#!/bin/sh\nprintf "%s\\n" "TIME_SECONDS: 0.25" "CHECKSUM: '+ checksum +'"\n')
        stub.chmod(0o755)
        target = root / name
        target.mkdir()
        output = target / 'csvagg-scan-cputime-fixture.json'
        sentinel = b'previous result\n'
        output.write_bytes(sentinel)
        proc = subprocess.run([sys.executable, str(runner), '--arch', 'fixture', '--mojo12', str(stub), '--cbin', str(stub), '--out-dir', str(target), '--warmup', '1', '--trials', '2'], capture_output=True, text=True)
        assert (proc.returncode == 0) == should_succeed, proc.stderr
        if should_succeed:
            data = json.loads(output.read_text())
            assert data['checksum'] == checksum.strip()
            assert len(data['variants']) == 3
            assert all(v['wall']['trials'] == [0.25, 0.25] for v in data['variants'].values())
        else:
            assert 'empty CHECKSUM' in proc.stderr
            assert output.read_bytes() == sentinel
        print(name, 'published' if should_succeed else 'rejected; prior output intact')
