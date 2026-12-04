"""Across-run A/B paired by scene time (the attract demo is the same every run): windows keyed by
their 5 s stamp; per key the mean of the A runs and of the B runs; effect = mean over keys of
(B - A) with its standard error. Usage: ab_paired.py MIN_CMDS a1.csv a2.csv -- b1.csv b2.csv"""
import csv, math, sys
from collections import defaultdict

min_cmds = float(sys.argv[1])
args = sys.argv[2:]
cut = args.index('--')
groups = {'A': args[:cut], 'B': args[cut + 1:]}
metrics = ['fps', 'draw_busy', 'cp_parse', 'p99', 'draw_cpu', 'draw_user', 'draw_sys', 'cp_cpu', 'rec_cpu']
data = {g: defaultdict(list) for g in groups}
for g, files in groups.items():
    for f in files:
        for r in csv.DictReader(open(f)):
            key = int(round(float(r['at']) / 5.0)) * 5
            if key >= 30:
                data[g][key].append(r)
keys = sorted(set(data['A']) & set(data['B']))
def mean(v): return sum(v) / len(v)
sel = [k for k in keys if mean([float(r['cmds']) for r in data['A'][k] + data['B'][k]]) >= min_cmds]
print(f'{len(sel)} paired scene windows (cmds >= {min_cmds:.0f}); runs A {len(groups["A"])}, B {len(groups["B"])}; '
      f'cmds/frame mean {mean([float(r["cmds"]) for k in sel for r in data["A"][k]]):.0f}')
print(f'{"metric":>10} {"A mean":>8} {"B mean":>8} {"B - A":>16}')
for m in metrics:
    diffs, a_all, b_all = [], [], []
    for k in sel:
        a = [float(r[m]) for r in data['A'][k] if r.get(m) not in (None, '')]
        b = [float(r[m]) for r in data['B'][k] if r.get(m) not in (None, '')]
        if a and b:
            diffs.append(mean(b) - mean(a)); a_all.append(mean(a)); b_all.append(mean(b))
    if len(diffs) < 3:
        continue
    d = mean(diffs)
    se = math.sqrt(sum((x - d) ** 2 for x in diffs) / (len(diffs) - 1) / len(diffs))
    print(f'{m:>10} {mean(a_all):8.2f} {mean(b_all):8.2f} {d:+8.2f} +- {se:5.2f}')
