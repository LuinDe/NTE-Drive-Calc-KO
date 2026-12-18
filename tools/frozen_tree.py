"""Make a copy of an upstream src tree that holds only the modules the official exe actually froze.

The official PyInstaller build leaves out modules nothing imports, so a raw `git archive` of the base commit has
extra modules that rebuild_exe_l10n.py would ADD to the exe.  This reads the PYZ table of contents of the official
exe and writes <out>/src containing only:
  - .py files whose module name is a src.* entry of the PYZ (module or package __init__),
  - every non-.py file (data such as .sql stays where it is; the rebuild tool ignores it).
Directories that end up without any .py file are kept only if they hold data files.

usage: python -I -B frozen_tree.py <official exe> <tree root containing src> <out root>   (out root must not exist)
"""
import marshal  # noqa: F401  (python 3.11 only; the PYZ is not unmarshalled here, only its TOC)
import os
import shutil
import struct
import sys
import zlib

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
exe_path, tree_root, out_root = sys.argv[1:4]
if os.path.exists(out_root):
    raise SystemExit(f"{out_root} exists")

MAGIC = b"MEI" + bytes([0x0C, 0x0B, 0x0A, 0x0B, 0x0E])
exe = open(exe_path, "rb").read()
cp = exe.rfind(MAGIC)
_magic, pkglen, tocpos, toclen, _pyver, _pylib = struct.unpack("!8sIIii64s", exe[cp:cp + 88])
start = cp + 88 - pkglen
toc = exe[start + tocpos:start + tocpos + toclen]
p, ents = 0, {}
while p < len(toc):
    elen, off, clen, ulen, cflag, typ = struct.unpack("!iIIIBc", toc[p:p + 18])
    ents[toc[p + 18:p + elen].rstrip(b"\0")] = (exe[start + off:start + off + clen], cflag, typ)
    p += elen
zname = [k for k, v in ents.items() if v[2] == b"z"][0]
pyz = ents[zname][0]
if ents[zname][1]:
    pyz = zlib.decompress(pyz)
# PYZ: magic(4) pyc magic(4) toc offset(4); TOC is a marshalled list of (name, (typecode, offset, length))
import marshal as _m  # noqa: E402
toc_off = struct.unpack("!I", pyz[8:12])[0]
pyz_toc = _m.loads(pyz[toc_off:])
names = {}
for name, (typecode, _off, _len) in pyz_toc:
    if name == "src" or name.startswith("src."):
        names[name] = typecode
print(f"official PYZ: {len(names)} src names "
      f"({sum(1 for t in names.values() if t == 0)} modules, {sum(1 for t in names.values() if t == 1)} packages, "
      f"{sum(1 for t in names.values() if t == 3)} namespace)")

src_root = os.path.join(tree_root, "src")
kept, dropped, data = 0, [], 0
for root, _dirs, files in os.walk(src_root):
    rel_dir = os.path.relpath(root, tree_root)
    for f in files:
        rel = os.path.join(rel_dir, f)
        if f.endswith(".py"):
            parts = rel[:-3].split(os.sep)
            if parts[-1] == "__init__":
                parts = parts[:-1]
            mod = ".".join(parts)
            if mod not in names:
                dropped.append(mod)
                continue
            kept += 1
        else:
            data += 1
        dst = os.path.join(out_root, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(os.path.join(root, f), dst)
missing = sorted(n for n, t in names.items() if t in (0, 1) and not os.path.exists(
    os.path.join(out_root, *n.split(".")) + (".py" if t == 0 else os.sep + "__init__.py")))
print(f"kept .py {kept}, dropped .py {len(dropped)}, data files {data}, PYZ names without a tree file: {len(missing)}")
for m in sorted(dropped):
    print("  - not frozen:", m)
for m in missing:
    print("  ! missing in tree:", m)
