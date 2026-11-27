"""Run a command and record a per-process memory/CPU timeline of its whole process tree.

usage: python3 -I timeline.py LABEL SUMMARY.jsonl TIMELINE.jsonl CMD ARGS...
Every ~100 ms, for each process in the tree: name, RssAnon (/proc/PID/status), user+sys CPU ticks
(/proc/PID/stat); for processes named `lake`, also `Anonymous` and `LazyFree` from smaps_rollup.
Also the enclosing cgroup's memory.stat (anon, file, pglazyfree) and memory.events (oom, oom_kill).
Each sample is one JSON line in TIMELINE. At exit, a summary line goes to SUMMARY, with:
  - t_first_kernel_s: when the first process that is not lake/env/bwrap/git/sh appeared
  - lake_*: the Lake process (the tree root named `lake`) before and after that point
  - kernel_peak_anon_mb: the largest RssAnon of any kernel process
  - cg_peak_anon_mb, oom_kill, exit, wall
Also checks whether any kernel process inherited a MIMALLOC_* variable (env_leak).
"""
import json, os, resource, subprocess, sys, time, threading

TICK = os.sysconf('SC_CLK_TCK')
HELPERS = {'lake', 'env', 'bwrap', 'git', 'sh', 'bash', 'which', 'timeline.py', 'python3'}

def tree(root):
    kids = {}
    for d in os.listdir('/proc'):
        if not d.isdigit(): continue
        try:
            with open(f'/proc/{d}/stat') as f: st = f.read()
            ppid = int(st[st.rindex(')') + 2:].split()[1])
            kids.setdefault(ppid, []).append(int(d))
        except (OSError, ValueError):
            pass
    out, todo = [], [root]
    while todo:
        p = todo.pop(); out.append(p); todo += kids.get(p, [])
    return out

def proc(pid):
    try:
        name, ra = '?', 0
        with open(f'/proc/{pid}/status') as f:
            for ln in f:
                if ln.startswith('Name:'): name = ln.split()[1]
                elif ln.startswith('RssAnon:'): ra = int(ln.split()[1])
        with open(f'/proc/{pid}/stat') as f: st = f.read()
        fl = st[st.rindex(')') + 2:].split()
        cpu = (int(fl[11]) + int(fl[12])) / TICK
        return name, ra, cpu
    except (OSError, ValueError, IndexError):
        return None, 0, 0

def smaps(pid):
    r = {}
    try:
        with open(f'/proc/{pid}/smaps_rollup') as f:
            for ln in f:
                k = ln.split(':')[0]
                if k in ('Rss', 'Anonymous', 'LazyFree'): r[k] = int(ln.split()[1])
    except OSError:
        pass
    return r

def cgdir():
    try:
        with open('/proc/self/cgroup') as f:
            rel = f.read().strip().split('::', 1)[1]
        d = '/sys/fs/cgroup' + rel
        return d if os.path.exists(d + '/memory.stat') else None
    except (OSError, IndexError):
        return None

def cgstat(d):
    r = {}
    try:
        with open(d + '/memory.stat') as f:
            for ln in f:
                k, v = ln.split()
                if k in ('anon', 'file', 'pglazyfree', 'pglazyfreed'): r[k] = int(v)
        with open(d + '/memory.events') as f:
            for ln in f:
                k, v = ln.split()
                if k in ('oom', 'oom_kill'): r[k] = int(v)
    except (OSError, ValueError):
        pass
    return r

def env_leak(pid):
    try:
        with open(f'/proc/{pid}/environ', 'rb') as f:
            return any(e.startswith(b'MIMALLOC_') for e in f.read().split(b'\0'))
    except OSError:
        return None

def main():
    label, summ, tl, cmd = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4:]
    t0 = time.monotonic()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    buf = []
    th = threading.Thread(target=lambda: buf.append(p.stdout.read())); th.start()
    cg = cgdir()
    t_kernel = None; lake_pid = None; leaks = set()
    lake_pre = {'peak_anon': 0, 'cpu': 0}; lake_post = {'max_anon': 0, 'min_anon': None, 'samples': []}
    kernel_peak = {}; cg_peak = 0; last_cg = {}
    with open(tl, 'w') as out:
        while p.poll() is None:
            t = round(time.monotonic() - t0, 2)
            rows = []
            for q in tree(p.pid):
                n, ra, cpu = proc(q)
                if n is None: continue
                row = {'pid': q, 'n': n, 'anon_kb': ra, 'cpu_s': round(cpu, 2)}
                if n == 'lake' and lake_pid is None: lake_pid = q
                if q == lake_pid: row.update({k.lower() + '_kb': v for k, v in smaps(q).items()})
                if n not in HELPERS:
                    kernel_peak[n] = max(kernel_peak.get(n, 0), ra)
                    if t_kernel is None: t_kernel = t
                    if q not in leaks and env_leak(q): leaks.add(q)
                rows.append(row)
            c = cgstat(cg) if cg else {}
            if c: cg_peak = max(cg_peak, c.get('anon', 0)); last_cg = c
            lr = next((r for r in rows if r['pid'] == lake_pid), None)
            if lr:
                if t_kernel is None:
                    lake_pre['peak_anon'] = max(lake_pre['peak_anon'], lr['anon_kb']); lake_pre['cpu'] = lr['cpu_s']
                    lake_pre['anon_at_spawn'] = lr['anon_kb']; lake_pre['t_last'] = t
                else:
                    a = lr['anon_kb']; lake_post['max_anon'] = max(lake_post['max_anon'], a)
                    lake_post['min_anon'] = a if lake_post['min_anon'] is None else min(lake_post['min_anon'], a)
                    lake_post['samples'].append(a); lake_post['lazyfree_kb'] = lr.get('lazyfree_kb')
            out.write(json.dumps({'t': t, 'procs': rows, 'cg': c}) + '\n')
            time.sleep(0.1)
    th.join(); wall = time.monotonic() - t0
    ru = resource.getrusage(resource.RUSAGE_CHILDREN)
    s = lake_post['samples']; med = sorted(s)[len(s) // 2] if s else None
    mb = lambda kb: None if kb is None else round(kb / 1024)
    rec = {'label': label, 'exit': p.returncode, 'wall_s': round(wall, 2), 't_first_kernel_s': t_kernel,
           'lake_pre_peak_anon_mb': mb(lake_pre['peak_anon']), 'lake_anon_at_spawn_mb': mb(lake_pre.get('anon_at_spawn')),
           'lake_cpu_at_spawn_s': lake_pre['cpu'],
           'lake_during_kernels_anon_mb': {'max': mb(lake_post['max_anon']), 'median': mb(med), 'min': mb(lake_post['min_anon'])},
           'lake_lazyfree_mb_last': mb(lake_post.get('lazyfree_kb')),
           'kernel_peak_anon_mb': {k: mb(v) for k, v in kernel_peak.items() if v > 10240},
           'cg_peak_anon_mb': round(cg_peak / 2**20) if cg else None,
           'cg_oom_kill': last_cg.get('oom_kill'), 'cg_pglazyfree': last_cg.get('pglazyfree'),
           'env_leak_to_kernels': bool(leaks),
           'max_child_maxrss_mb': round(ru.ru_maxrss / 1024), 'user_s': round(ru.ru_utime, 1), 'sys_s': round(ru.ru_stime, 1),
           'cmd': ' '.join(cmd)[:300], 'tail': (buf[0] if buf else b'').decode(errors='replace')[-300:]}
    with open(summ, 'a') as f: f.write(json.dumps(rec) + '\n')
    print(json.dumps({k: rec[k] for k in rec if k not in ('cmd', 'tail')}))

main()
