#!/usr/bin/env python3
"""Apply the project DHCP patch by exact context blocks, independent of line offsets."""
import pathlib
import sys

if len(sys.argv) != 3:
    raise SystemExit("usage: apply_patch_exact.py PATCH_FILE SOURCE_ROOT")

patch_path = pathlib.Path(sys.argv[1])
root = pathlib.Path(sys.argv[2])
lines = patch_path.read_text(encoding="utf-8").splitlines()
i = 0
changed = 0
while i < len(lines):
    if not lines[i].startswith("diff --git "):
        i += 1
        continue
    parts = lines[i].split()
    target = parts[3][2:]  # b/path
    path = root / target
    i += 1
    hunks = []
    while i < len(lines) and not lines[i].startswith("diff --git "):
        if not lines[i].startswith("@@ "):
            i += 1
            continue
        i += 1
        old, new = [], []
        while i < len(lines) and not lines[i].startswith("@@ ") and not lines[i].startswith("diff --git "):
            line = lines[i]
            if line.startswith(" "):
                old.append(line[1:])
                new.append(line[1:])
            elif line.startswith("-"):
                old.append(line[1:])
            elif line.startswith("+"):
                new.append(line[1:])
            elif line.startswith("\\"):
                pass
            else:
                raise SystemExit(f"unexpected patch line in {target}: {line!r}")
            i += 1
        hunks.append((old, new))
    if not path.is_file():
        raise SystemExit(f"missing target file: {path}")
    content = path.read_text(encoding="utf-8")
    for number, (old, new) in enumerate(hunks, 1):
        old_block = "\n".join(old) + "\n"
        new_block = "\n".join(new) + "\n"
        count = content.count(old_block)
        if count != 1:
            raise SystemExit(f"{target} hunk {number}: expected one exact context match, found {count}; starts with {old[:2]!r}")
        content = content.replace(old_block, new_block, 1)
        changed += 1
    path.write_text(content, encoding="utf-8", newline="\n")
    print(f"Applied {len(hunks)} DHCP hunk(s): {target}")
print(f"DHCP patch applied: {changed} hunk(s)")
