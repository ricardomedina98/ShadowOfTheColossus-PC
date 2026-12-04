"""Summarises a perf call-graph profile of one thread (perf script text on stdin): leaf (self) and
inclusive shares per symbol, and inclusive shares per category (regexes on the stack), as % of
samples and as ms per frame given FRAMES and HZ. Usage:
  perf script -i X.data -F ip,sym --no-demangle? | perf_analyze.py <frames> <hz> [top]"""
import re, sys
from collections import Counter

frames, hz = float(sys.argv[1]), float(sys.argv[2])
top = int(sys.argv[3]) if len(sys.argv) > 3 else 40
CATS = [
    ('ops: ExecuteBackOp / draws / dispatches', r'ExecuteBackOp|Rasterizer::Draw|Rasterizer::DispatchDirect|DispatchIndirect'),
    ('  BindResources / BindTextures / BindBuffers', r'BindResources|BindTextures|BindBuffers'),
    ('  ObtainBuffer', r'BufferCache::ObtainBuffer'),
    ('  SynchronizeMemory / CollectUploads (uploads)', r'SynchronizeMemory|CollectUploads|SynchronizeBuffer'),
    ('guest commands: ProcessCommands', r'ProcessCommands'),
    ('  FinishAsyncReadback / readbacks', r'FinishAsyncReadback|BeginAsyncReadback|ApplyDownloads|Readback'),
    ('page protection (user side)', r'runtime_memory_gpu_protect|AddressSpace::Protect|UpdatePageWatchers|PageManager'),
    ('replicator HLE', r'ExecuteReplicateShaderHLE|ReplaceChangedPages|BuildTable|ExecuteShaderHLE'),
    ('texture cache', r'TextureCache'),
    ('recorder hand-off / scheduler', r'Scheduler::|Recorder|RecordDeferred'),
    ('locks: rwlock / mutex / futex', r'pthread_rwlock|pthread_mutex|__lll_lock|futex|std::mutex|lock_slow|read_lock|write_lock'),
    ('spin / pause / yield', r'sched_yield|SpinWait|spin|_mm_pause|Pause'),
    ('memcpy / memmove / memset', r'__memcpy|memmove|__memset|memcpy_avx|memmove_avx'),
    ('memcmp', r'memcmp|__memcmp'),
    ('hashing (XXH)', r'XXH|Hash'),
    ('Vulkan driver (libnvidia / libvulkan)', r'libnvidia|libvulkan|\[unknown\].*nvidia'),
]
self_c, incl_c, cat_c = Counter(), Counter(), Counter()
n = 0
stack = []

def flush():
    global n, stack
    if not stack:
        return
    n += 1
    syms = [s for s in stack]
    self_c[syms[0]] += 1
    for s in set(syms):
        incl_c[s] += 1
    joined = '\n'.join(syms)
    for name, rx in CATS:
        if re.search(rx, joined):
            cat_c[name] += 1
    stack = []

for line in sys.stdin:
    line = line.rstrip('\n')
    if not line.strip():
        flush()
        continue
    if not line.startswith((' ', '\t')):
        flush()
        continue
    parts = line.strip().split(None, 1)
    rest = parts[1] if len(parts) > 1 else '?'
    m = re.match(r'(.*?)(?:\+0x[0-9a-f]+)? \((.*)\)$', rest)
    sym, dso = (m.group(1), m.group(2).split('/')[-1]) if m else (rest, '')
    if sym in ('[unknown]', ''):
        sym = f'[unknown] {dso}'
    stack.append(sym[:150])
flush()
ms = lambda c: c / hz * 1000.0 / frames
print(f'{n} samples at {hz:.0f} Hz = {n / hz:.2f} s on CPU (user) over {frames:.0f} frames = {ms(n):.2f} ms/frame')
print('\n== categories (inclusive; nested rows are part of the row above; overlaps possible)')
for name, _ in CATS:
    c = cat_c[name]
    print(f'{100 * c / n:6.1f}%  {ms(c):6.2f} ms/frame  {name}')
print(f'\n== top {top} self (leaf)')
for s, c in self_c.most_common(top):
    print(f'{100 * c / n:6.1f}%  {ms(c):6.2f}  {s}')
print(f'\n== top {top} inclusive')
for s, c in incl_c.most_common(top):
    print(f'{100 * c / n:6.1f}%  {ms(c):6.2f}  {s}')
