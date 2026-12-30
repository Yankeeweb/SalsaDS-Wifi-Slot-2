#!/usr/bin/env python3
"""Correct PS3 sockaddr_in length and assign a distinct v1.1 log tag."""
import os
import pathlib
import re
import sys

if len(sys.argv) != 2:
    raise SystemExit("usage: SalsaDS-Shared-Network-UDP-v1.1-apply.py SOURCE_ROOT")
root = pathlib.Path(sys.argv[1])

def replace_once(rel, old, new):
    path = root / rel
    data = path.read_text(encoding="utf-8")
    count = data.count(old)
    if count != 1:
        raise SystemExit(f"{rel}: expected exactly one anchor, found {count}: {old!r}")
    path.write_text(data.replace(old, new, 1), encoding="utf-8", newline="\n")
    print(f"UDP v1.1 corrected: {rel}")

replace_once(
    "src/platform/ps3/nettest.c",
    "\tlocal.sin_family = AF_INET;\n",
    "\tlocal.sin_len = sizeof local;\n\tlocal.sin_family = AF_INET;\n",
)
main = root / "tests/phase1/nucleo/main.c"
data = main.read_text(encoding="utf-8")
pattern = r'salsads_log_init_banner\("sharednet-[^"]+", banner\);'
if len(re.findall(pattern, data)) != 1:
    raise SystemExit("main.c: expected exactly one sharednet v1 log tag")
run_id = os.environ.get("GITHUB_RUN_ID", "local")
data = re.sub(pattern, f'salsads_log_init_banner("sharednetv11-{run_id}", banner);', data, count=1)
main.write_text(data, encoding="utf-8", newline="\n")
print(f"UDP v1.1 log tag: sharednetv11-{run_id}")
