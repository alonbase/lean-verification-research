"""Run a command and sample the anonymous RSS of its whole process tree.

usage: python3 -I treemem.py LABEL OUT.jsonl CMD ARGS...
Every 50 ms: the sum of RssAnon over the command and all its descendants (end-to-end peak, e.g.
Lake plus the leanchecker it spawns), and the peak per executable name. Also records wall time,
exit code and the largest single-process maxrss from getrusage (exact high-water mark, includes
file-backed pages). Sampling can miss a peak shorter than 50 ms; maxrss cannot.
Also samples the enclosing cgroup's `anon` (memory.stat), which charges every page once, so a
forked-but-not-yet-exec'd child cannot be double counted; and records the cgroup's memory.peak
(exact, but includes page cache) at exit. cg_* fields include this sampler's own few MB.
"""
import json, os, resource, subprocess, sys, time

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

def anon(pid):
    try:
        name, a = '?', 0
        with open(f'/proc/{pid}/status') as f:
            for ln in f:
                if ln.startswith('Name:'): name = ln.split()[1]
                elif ln.startswith('RssAnon:'): a = int(ln.split()[1])
        return name, a
    except OSError:
        return None, 0

def cgdir():
    try:
        with open('/proc/self/cgroup') as f:
            rel = f.read().strip().split('::', 1)[1]
        d = '/sys/fs/cgroup' + rel
        return d if os.path.exists(d + '/memory.stat') else None
    except (OSError, IndexError):
        return None

def cganon(d):
    try:
        with open(d + '/memory.stat') as f:
            for ln in f:
                if ln.startswith('anon '): return int(ln.split()[1])
    except OSError:
        pass
    return 0

def cgpeak(d):
    try:
        with open(d + '/memory.peak') as f: return round(int(f.read()) / 2**20)
    except (OSError, TypeError, ValueError):
        return None

def main():
    label, outp, cmd = sys.argv[1], sys.argv[2], sys.argv[3:]
    t0 = time.monotonic()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    peak_sum, peak_by = 0, {}
    cg = cgdir(); cg_start = cganon(cg) if cg else 0; cg_peak = cg_start
    import threading
    buf = []
    th = threading.Thread(target=lambda: buf.append(p.stdout.read())); th.start()
    while p.poll() is None:
        s = 0
        for q in tree(p.pid):
            n, a = anon(q)
            if n is None: continue
            s += a; peak_by[n] = max(peak_by.get(n, 0), a)
        peak_sum = max(peak_sum, s)
        if cg: cg_peak = max(cg_peak, cganon(cg))
        time.sleep(0.05)
    th.join(); wall = time.monotonic() - t0
    ru = resource.getrusage(resource.RUSAGE_CHILDREN)
    out = (buf[0] if buf else b'').decode(errors='replace')
    rec = {"label": label, "exit": p.returncode, "wall_s": round(wall, 2),
           "tree_peak_anon_mb": round(peak_sum / 1024), "peak_anon_mb_by_exe": {k: round(v / 1024) for k, v in sorted(peak_by.items()) if v > 10240},
           "cg_peak_anon_mb": round(cg_peak / 2**20) if cg else None, "cg_start_anon_mb": round(cg_start / 2**20) if cg else None,
           "cg_memory_peak_mb": cgpeak(cg),
           "max_child_maxrss_mb": round(ru.ru_maxrss / 1024), "user_s": round(ru.ru_utime, 1), "sys_s": round(ru.ru_stime, 1),
           "cmd": ' '.join(cmd)[:300], "tail": out[-400:]}
    with open(outp, 'a') as f: f.write(json.dumps(rec) + '\n')
    print(json.dumps({k: rec[k] for k in ('label', 'exit', 'wall_s', 'tree_peak_anon_mb', 'cg_peak_anon_mb', 'cg_memory_peak_mb', 'peak_anon_mb_by_exe', 'max_child_maxrss_mb')}))

main()
