#!/usr/bin/env python3
"""Reject ambiguous diagnostic stdout; synthetic protocol, not performance."""
import json
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

runner = Path(sys.argv[1]).resolve()
fixed = sys.argv[2] == "fixed"
cases = [
    ("single", ["TIME_SECONDS: 0.25", "CHECKSUM: 42"], None),
    ("zero_checksum", ["TIME_SECONDS: 0.25", "CHECKSUM: 0"], None),
    ("duplicate_time_equal", ["TIME_SECONDS: 0.25", "TIME_SECONDS: 0.25", "CHECKSUM: 42"], "TIME_SECONDS"),
    ("duplicate_time_conflict", ["TIME_SECONDS: 0.5", "TIME_SECONDS: 0.25", "CHECKSUM: 42"], "TIME_SECONDS"),
    ("duplicate_checksum_equal", ["TIME_SECONDS: 0.25", "CHECKSUM: 42", "CHECKSUM: 42"], "CHECKSUM"),
    ("duplicate_checksum_conflict", ["TIME_SECONDS: 0.25", "CHECKSUM: 99", "CHECKSUM: 42"], "CHECKSUM"),
    ("empty_then_valid_checksum", ["TIME_SECONDS: 0.25", "CHECKSUM: ", "CHECKSUM: 42"], "CHECKSUM"),
]
with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    for name, lines, duplicate in cases:
        stub = root / "fixture"
        stub.write_text("#!/bin/sh\nprintf '%s\\n' " + " ".join(map(shlex.quote, lines)) + "\n")
        stub.chmod(0o755)
        target = root / name
        target.mkdir()
        output = target / "csvagg-scan-cputime-fixture.json"
        sentinel = b"previous result\n"
        output.write_bytes(sentinel)
        proc = subprocess.run([sys.executable, str(runner), "--arch", "fixture", "--mojo12", str(stub), "--cbin", str(stub), "--out-dir", str(target), "--warmup", "1", "--trials", "2"], capture_output=True, text=True)
        if fixed and duplicate:
            assert proc.returncode != 0 and f"duplicate {duplicate}" in proc.stderr, proc.stderr
            assert output.read_bytes() == sentinel
        else:
            assert proc.returncode == 0, proc.stderr
            data = json.loads(output.read_text())
            assert data["checksum"] == ("0" if name == "zero_checksum" else "42")
            assert len(data["variants"]) == 3
            assert all(v["wall"]["trials"] == [0.25, 0.25] for v in data["variants"].values())
        print(name, "published" if proc.returncode == 0 else "rejected")
