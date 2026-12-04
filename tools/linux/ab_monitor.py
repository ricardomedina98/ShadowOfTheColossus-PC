"""In-run A/B monitor for Shadow of the Colossus on Linux. Follows the session log; at every 'SOTC FPS'
window line (5 s, SOTC_FPS=1) it records the window with the toggle state that was active and the
per-thread CPU time from /proc (user/system ms per frame for GpuDraw, the CP and the recorder), then
writes the next state's mask to BB_TOGGLE_FILE. Usage:
  ab_monitor.py <log> <toggle_file> <out.csv> <schedule: state,state,...> <seconds>
States: base (default mask), cp (bit 20 clear), dr (bit 41 clear), both. AB_EXE_MATCH: a part
of the game's executable path, to pick one copy when several are installed."""
import csv, os, re, sys, time

log_path, toggle, out_path, schedule, seconds = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4].split(','), float(sys.argv[5])
DEFAULT = (1 << 20) | (1 << 39) | (1 << 41) | (1 << 59) | (1 << 60)
MASKS = {'base': DEFAULT, 'cp': DEFAULT & ~(1 << 20), 'dr': DEFAULT & ~(1 << 41),
         'both': DEFAULT & ~(1 << 20) & ~(1 << 41)}
TICK_MS = 1000.0 / os.sysconf('SC_CLK_TCK')
THREADS = {'draw': 'shadPS4:GpuDraw', 'cp': 'shadPS4:GpuComm', 'rec': 'shadPS4:GpuReco'}

def set_state(i):
    with open(toggle, 'w') as f:
        f.write(str(MASKS[schedule[i % len(schedule)]]))

def game_pid():
    for p in os.listdir('/proc'):
        if p.isdigit():
            try:
                exe = os.readlink(f'/proc/{p}/exe')
            except OSError:
                continue
            if exe.endswith('/bin/bb-probe') and os.environ.get('AB_EXE_MATCH', '') in exe:
                return int(p)
    return None

def thread_times(pid):
    """name -> (user ms, system ms, on-cpu ns) for the threads in THREADS."""
    out = {}
    try:
        for tid in os.listdir(f'/proc/{pid}/task'):
            try:
                comm = open(f'/proc/{pid}/task/{tid}/comm').read().strip()
                for key, name in THREADS.items():
                    if comm == name and key not in out:
                        f = open(f'/proc/{pid}/task/{tid}/stat').read().rsplit(')', 1)[1].split()
                        run_ns = int(open(f'/proc/{pid}/task/{tid}/schedstat').read().split()[0])
                        out[key] = (int(f[11]) * TICK_MS, int(f[12]) * TICK_MS, run_ns)
            except OSError:
                continue
    except OSError:
        pass
    return out

set_state(0)
state_i = 0
start = time.time()
# The launcher rotates the old log before the game starts: open the new one once bb-probe runs.
pid = None
while pid is None and time.time() - start < 120:
    time.sleep(0.5)
    pid = game_pid()
time.sleep(2)
prev_times = thread_times(pid) if pid else None
fh = open(log_path, errors='replace')
rows, threads_line, frames_line = [], None, None
fps_re = re.compile(r'^SOTC FPS ([\d.]+) at (\d+)s; (\d+) cmds/frame')
thr_re = re.compile(r'draw busy ([\d.]+) ms, command parse ([\d.]+) ms')
frm_re = re.compile(r'^SOTC FRAMES p50 ([\d.]+) ms, p99 ([\d.]+) ms')
while time.time() - start < seconds:
    line = fh.readline()
    if not line:
        time.sleep(0.05)
        if pid is None:
            pid = game_pid()
            prev_times = thread_times(pid) if pid else None
        continue
    if (m := thr_re.search(line)):
        threads_line = m.groups()
    elif (m := frm_re.search(line)):
        frames_line = m.groups()
    elif (m := fps_re.search(line)):
        fps, at, cmds = float(m[1]), int(m[2]), int(m[3])
        now_times = thread_times(pid) if pid else {}
        flips = max(fps * 5.0, 1.0)
        row = {'at': at, 'state': schedule[state_i % len(schedule)], 'fps': fps, 'cmds': cmds,
               'draw_busy': threads_line[0] if threads_line else '', 'cp_parse': threads_line[1] if threads_line else '',
               'p50': frames_line[0] if frames_line else '', 'p99': frames_line[1] if frames_line else '',
               'load1': open('/proc/loadavg').read().split()[0]}
        for key in THREADS:
            if prev_times and key in prev_times and key in now_times:
                u0, s0, r0 = prev_times[key]; u1, s1, r1 = now_times[key]
                row[f'{key}_user'] = round((u1 - u0) / flips, 3)
                row[f'{key}_sys'] = round((s1 - s0) / flips, 3)
                row[f'{key}_cpu'] = round((r1 - r0) / 1e6 / flips, 3)
        rows.append(row)
        prev_times = now_times
        threads_line = frames_line = None
        state_i += 1
        set_state(state_i)
fields = ['at', 'state', 'fps', 'cmds', 'draw_busy', 'cp_parse', 'p50', 'p99', 'load1'] + \
    [f'{k}_{m}' for k in THREADS for m in ('user', 'sys', 'cpu')]
with open(out_path, 'w', newline='') as f:
    w = csv.DictWriter(f, fieldnames=fields)
    w.writeheader()
    w.writerows(rows)
print(f'{len(rows)} windows -> {out_path}')
