"""Thread stacks of a hung bb-probe without ptrace: saves /proc/<pid>/maps and the thread names,
sends SIGUSR2 to every thread (bb-probe's thread_dump handler walks the frame pointers into the
session log), waits, then symbolizes the 'tid=... rip=...' lines of the log with addr2line.
  hang_dump.py <pid> <log> <out_prefix>"""
import ctypes, os, re, subprocess, sys, time

pid, log, out = int(sys.argv[1]), sys.argv[2], sys.argv[3]
maps = open(f'/proc/{pid}/maps').read()
open(out + '.maps', 'w').write(maps)
names = {}
for tid in os.listdir(f'/proc/{pid}/task'):
    try:
        names[int(tid)] = open(f'/proc/{pid}/task/{tid}/comm').read().strip()
    except OSError:
        pass
start = os.path.getsize(log)
libc = ctypes.CDLL(None, use_errno=True)
for tid in names:
    libc.syscall(234, pid, tid, 12)  # SYS_tgkill, SIGUSR2
    time.sleep(0.02)
time.sleep(1.0)
text = open(log, 'rb').read()[start:].decode(errors='replace')
regions = []
for line in maps.splitlines():
    p = line.split()
    if len(p) >= 6 and p[1][2] == 'x':
        lo, hi = (int(x, 16) for x in p[0].split('-'))
        regions.append((lo, hi, int(p[2], 16), p[5]))
def where(addr):
    for lo, hi, off, path in regions:
        if lo <= addr < hi:
            return path, addr - lo + off
    return None, addr
cache = {}
def sym(addr):
    path, off = where(addr)
    if not path or not os.path.exists(path):
        return f'{addr:#x}'
    key = (path, off)
    if key not in cache:
        r = subprocess.run(['addr2line', '-f', '-C', '-i', '-e', path, hex(off)], capture_output=True, text=True)
        fn = r.stdout.splitlines()[0] if r.stdout else '?'
        cache[key] = f'{os.path.basename(path)}+{off:#x} {fn[:120]}'
    return cache[key]
with open(out + '.stacks', 'w') as f:
    cur = None
    for line in text.splitlines():
        m = re.search(r'tid=([0-9a-f]+) (rip|stack)=([0-9a-f]+)', line)
        if not m:
            continue
        tid, kind, addr = int(m[1], 16), m[2], int(m[3], 16)
        if tid != cur:
            f.write(f'\n== tid {tid} {names.get(tid, "?")}\n')
            cur = tid
        f.write(f'  {sym(addr)}\n' if kind == 'rip' else f'    ? {sym(addr)}\n')
print(f'{len(names)} threads signalled; stacks -> {out}.stacks')
