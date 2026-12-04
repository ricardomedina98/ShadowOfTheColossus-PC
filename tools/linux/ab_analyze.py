"""ANCOVA of in-run A/B windows (ab_monitor.py CSVs): metric = a + b*cmds + sum_s c_s*[state=s] (+ run
dummies), effect of each state against 'base' with its standard error. Usage:
  ab_analyze.py MIN_CMDS MIN_AT file.csv [file.csv ...]"""
import csv, math, sys


def inverse(a):
    """Gauss-Jordan inverse of a small square matrix (lists)."""
    n = len(a)
    m = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(a)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-12:
            raise ValueError('singular')
        m[c], m[p] = m[p], m[c]
        piv = m[c][c]
        m[c] = [v / piv for v in m[c]]
        for r in range(n):
            if r != c and m[r][c]:
                f = m[r][c]
                m[r] = [vr - f * vc for vr, vc in zip(m[r], m[c])]
    return [row[n:] for row in m]


def mean(v):
    return sum(v) / len(v)

min_cmds, min_at = float(sys.argv[1]), float(sys.argv[2])
rows = []
for run, path in enumerate(sys.argv[3:]):
    for r in csv.DictReader(open(path)):
        if float(r['cmds']) >= min_cmds and float(r['at']) >= min_at:
            r['run'] = run
            rows.append(r)
states = [s for s in ('cp', 'dr', 'both') if any(r['state'] == s for r in rows)]
runs = sorted({r['run'] for r in rows})
metrics = ['fps', 'draw_busy', 'cp_parse', 'p99', 'draw_cpu', 'draw_user', 'draw_sys', 'cp_cpu', 'cp_sys', 'rec_cpu']
print(f"windows: {len(rows)} (cmds >= {min_cmds:.0f}, at >= {min_at:.0f}s); per state: " +
      ", ".join(f"{s} {sum(r['state'] == s for r in rows)}" for s in ['base'] + states) +
      f"; cmds/frame mean {mean([float(r['cmds']) for r in rows]):.0f}; load1 {min(float(r['load1']) for r in rows):.1f}-{max(float(r['load1']) for r in rows):.1f}")
print(f"{'metric':>10} {'base mean':>10} " + " ".join(f"{s + ' effect':>16}" for s in states))
for m in metrics:
    data = [(r, float(r[m])) for r in rows if r.get(m) not in (None, '')]
    if len(data) < len(states) + len(runs) + 3:
        continue
    X = []
    y = []
    for r, v in data:
        row = [1.0, float(r['cmds'])] + [1.0 if r['state'] == s else 0.0 for s in states] + \
              [1.0 if r['run'] == k else 0.0 for k in runs[1:]]
        X.append(row)
        y.append(v)
    k = len(X[0])
    xtx = [[sum(X[i][a] * X[i][b] for i in range(len(X))) for b in range(k)] for a in range(k)]
    xty = [sum(X[i][a] * y[i] for i in range(len(X))) for a in range(k)]
    try:
        inv = inverse(xtx)
    except ValueError:
        continue
    beta = [sum(inv[a][b] * xty[b] for b in range(k)) for a in range(k)]
    resid = [y[i] - sum(X[i][a] * beta[a] for a in range(k)) for i in range(len(X))]
    dof = max(len(y) - k, 1)
    s2 = sum(e * e for e in resid) / dof
    base_mean = mean([v for r, v in data if r['state'] == 'base'])
    cells = [f"{beta[2 + i]:+7.2f} +- {math.sqrt(inv[2 + i][2 + i] * s2):5.2f}" for i in range(len(states))]
    print(f"{m:>10} {base_mean:10.2f} " + " ".join(f"{c:>16}" for c in cells))
