"""Offline symbolization of a thread dump already in a session log: resym.py <log> <maps> <out.stacks>"""
import os, re, subprocess, sys
log, maps_path, out = sys.argv[1:4]
maps = open(maps_path).read()
regions = []
for line in maps.splitlines():
    p = line.split()
    if len(p) >= 6 and p[1][2] == 'x':
        lo, hi = (int(x, 16) for x in p[0].split('-'))
        regions.append((lo, hi, int(p[2], 16), p[5]))
cache = {}
def sym(addr):
    for lo, hi, off, path in regions:
        if lo <= addr < hi:
            key = (path, addr - lo + off)
            if key not in cache:
                r = subprocess.run(['addr2line', '-f', '-C', '-e', path, hex(key[1])], capture_output=True, text=True)
                cache[key] = f'{os.path.basename(path)}+{key[1]:#x} {(r.stdout.splitlines() or ["?"])[0][:130]}'
            return cache[key]
    return f'{addr:#x}'
cur = None
with open(out, 'w') as f:
    for line in open(log, errors='replace'):
        m = re.search(r'tid=([0-9a-f]+) (rip|stack|rdi)=([0-9a-f]+)', line)
        if not m:
            continue
        tid, kind, addr = int(m[1], 16), m[2], int(m[3], 16)
        if tid != cur:
            f.write(f'\n== tid {tid}\n'); cur = tid
        if kind == 'rdi':
            f.write(f'  (rdi {addr:#x})\n')
        else:
            f.write(f'  {sym(addr)}\n' if kind == 'rip' else f'    ? {sym(addr)}\n')
