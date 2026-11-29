"""Run one checker invocation and measure it; or finish its result line (research only).

usage:
  python3 -I measure.py run RUNDIR [--scope-unit UNIT --cap MB] -- CMD ARGS...
      Runs CMD with stdout/stderr to RUNDIR/{stdout,stderr}.txt. Every ~100 ms it samples its own cgroup
      (run it inside the `systemd-run --scope` that carries the memory cap; then that scope is the
      cgroup): memory.current, memory.stat anon/file, memory.events oom_kill, plus RssAnon summed over
      the process tree and /proc/PID/io of each process. Timeline -> RUNDIR/timeline.jsonl,
      partial result -> RUNDIR/partial.json. Kernel 5.15 has no memory.peak: peaks are sampled lower bounds.
  python3 -I measure.py finish RUNDIR RESULTS.jsonl KEY=VALUE...
      Merges RUNDIR/partial.json with the KEY=VALUE fields given by run_one.sh (label, config, round, cap,
      input path and sha256 before/after, binary hashes, ...), derives the verdict, phases, two-pass
      path and phase memory, checks the expected counts if given (EXPECT_DECLS / EXPECT_EXPRS), and
      appends one JSON line (schema: result_schema.json) to RESULTS.jsonl. Prints a one-line summary.
"""
import hashlib, json, os, re, resource, subprocess, sys, time

def cgdir():
    try:
        rel = open('/proc/self/cgroup').read().strip().split('::', 1)[1]
        d = '/sys/fs/cgroup' + rel
        return d if os.path.exists(d + '/memory.stat') else None
    except (OSError, IndexError):
        return None

def readkv(path, keys):
    r = {}
    try:
        for ln in open(path):
            k, v = ln.split()[:2]
            if k in keys: r[k] = int(v)
    except (OSError, ValueError):
        pass
    return r

def tree(root):
    kids = {}
    for d in os.listdir('/proc'):
        if not d.isdigit(): continue
        try:
            st = open(f'/proc/{d}/stat').read()
            kids.setdefault(int(st[st.rindex(')') + 2:].split()[1]), []).append(int(d))
        except (OSError, ValueError):
            pass
    out, todo = [], [root]
    while todo:
        p = todo.pop(); out.append(p); todo += kids.get(p, [])
    return out

def proc_anon_io(pid):
    a, io = 0, {}
    try:
        for ln in open(f'/proc/{pid}/status'):
            if ln.startswith('RssAnon:'): a = int(ln.split()[1]) * 1024
        for ln in open(f'/proc/{pid}/io'):
            k, v = ln.split(':'); io[k] = int(v)
    except (OSError, ValueError):
        pass
    return a, io

def scope_cg(unit, timeout=10.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        v = subprocess.run(['systemctl', '--user', 'show', '-p', 'ControlGroup', '--value', unit + '.scope'],
                           capture_output=True, text=True).stdout.strip()
        if v and os.path.exists('/sys/fs/cgroup' + v + '/memory.stat'):
            return '/sys/fs/cgroup' + v
        time.sleep(0.05)
    return None

def run(rundir, cmd, unit=None, cap=None):
    # With --scope-unit/--cap, measure.py stays OUTSIDE the capped cgroup and starts the command in a new
    # `systemd-run --user --scope` (MemoryMax=cap, MemorySwapMax=0, OOMPolicy=continue), sampling that scope.
    # (Inside the scope, the OOM killer also killed measure.py once: F0, base run.)
    os.makedirs(rundir, exist_ok=True)
    if unit:
        cmd = ['systemd-run', '--user', '--quiet', '--scope', '--unit', unit, '-p', f'MemoryMax={cap}M',
               '-p', 'MemorySwapMax=0', '-p', 'OOMPolicy=continue', '--'] + cmd
    cg = None if unit else cgdir()
    st0 = os.statvfs('/'); free0 = st0.f_bavail * st0.f_frsize
    ev0 = readkv(cg + '/memory.events', ('oom_kill',)) if cg else {}
    t0 = time.monotonic(); started = time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
    fo = open(os.path.join(rundir, 'stdout.txt'), 'wb'); fe = open(os.path.join(rundir, 'stderr.txt'), 'wb')
    p = subprocess.Popen(cmd, stdout=fo, stderr=fe)
    if unit:
        cg = scope_cg(unit); ev0 = {'oom_kill': 0}
    io_last = {}; n = 0; oomseen = 0
    pk = {'cg_anon': 0, 'cg_current': 0, 'rss_anon': 0}
    with open(os.path.join(rundir, 'timeline.jsonl'), 'w', newline='\n') as tl:
        while p.poll() is None:
            t = round(time.monotonic() - t0, 2)
            if cg:
                oomseen = max(oomseen, readkv(cg + '/memory.events', ('oom_kill',)).get('oom_kill', 0))
            ra = 0
            for q in tree(p.pid):
                a, io = proc_anon_io(q); ra += a
                if io: io_last[q] = io
            ms = readkv(cg + '/memory.stat', ('anon', 'file')) if cg else {}
            try: cur = int(open(cg + '/memory.current').read()) if cg else 0
            except (OSError, ValueError): cur = 0
            pk['cg_anon'] = max(pk['cg_anon'], ms.get('anon', 0)); pk['cg_current'] = max(pk['cg_current'], cur)
            pk['rss_anon'] = max(pk['rss_anon'], ra)
            tl.write(json.dumps({'t': t, 'anon': ms.get('anon'), 'file': ms.get('file'), 'cur': cur, 'rss_anon': ra}) + '\n')
            n += 1
            time.sleep(0.1)
    wall = time.monotonic() - t0
    fo.close(); fe.close()
    ru = resource.getrusage(resource.RUSAGE_CHILDREN)
    ev1 = readkv(cg + '/memory.events', ('oom_kill',)) if cg else {}
    ev1['oom_kill'] = max(ev1.get('oom_kill', 0), oomseen)
    st1 = os.statvfs('/'); free1 = st1.f_bavail * st1.f_frsize
    rc = p.returncode
    part = {'started_utc': started, 'cmd': cmd, 'cgroup': cg, 'exit': rc if rc >= 0 else None,
            'signal': -rc if rc < 0 else None, 'wall_s': round(wall, 2),
            'user_s': round(ru.ru_utime, 1), 'sys_s': round(ru.ru_stime, 1), 'maxrss_mib': round(ru.ru_maxrss / 1024),
            'cg_peak_anon_mib': round(pk['cg_anon'] / 2**20) if cg else None,
            'cg_peak_current_mib': round(pk['cg_current'] / 2**20) if cg else None,
            'rss_anon_peak_mib': round(pk['rss_anon'] / 2**20),
            'oom_kill': (ev1.get('oom_kill', 0) - ev0.get('oom_kill', 0)) if cg else None,
            'read_bytes': sum(v.get('read_bytes', 0) for v in io_last.values()),
            'rchar': sum(v.get('rchar', 0) for v in io_last.values()),
            'guest_free_delta_mib': round((free1 - free0) / 2**20), 'n_samples': n, 'sample_interval_s': 0.1}
    json.dump(part, open(os.path.join(rundir, 'partial.json'), 'w', newline='\n'), indent=1)
    return rc

DECL_LINE = re.compile(r'leanchecker two-pass: (streaming|fallback)\s*\(?(.*)')
def parse_stderr(txt):
    ph, slow, p2 = {}, [], {'path': None}
    for ln in txt.splitlines():
        m = re.match(r'PHASE (\w+) ms=(\d+)', ln)
        if m:
            if m.group(1) == 'slow_decl':
                mm = re.search(r'ms=(\d+) end_ms=(\d+) name=(.*)', ln)
                if mm and len(slow) < 200: slow.append([int(mm.group(1)), int(mm.group(2)), mm.group(3)[:200]])
            else:
                ph.setdefault(m.group(1) + '_s', int(m.group(2)) / 1000)
            continue
        m = re.match(r'PHASE release_ms=(\d+) released_theorems=(\d+)', ln)
        if m: ph['release_s'] = int(m.group(1)) / 1000; ph['released_theorems'] = int(m.group(2)); continue
        m = re.match(r'PHASE p2 (.*)', ln)
        if m:
            for kv in m.group(1).split():
                if '=' in kv:
                    k, v = kv.split('=', 1); p2['stat_' + k] = int(v) if v.isdigit() else v
            continue
        m = DECL_LINE.match(ln)
        if m and p2['path'] is None:
            p2['path'] = m.group(1); p2['detail'] = m.group(2)[:400]
            if m.group(1) == 'streaming':
                for k, rx in (('decl_lines', r'(\d+) declaration lines'), ('exprs', r'(\d+) expressions'),
                              ('lastuse_bytes', r'last-use table (\d+) bytes')):
                    mm = re.search(rx, ln)
                    if mm: p2[k] = int(mm.group(1))
                p2['table'] = 'dense' if 'dense id table' in ln else ('live' if 'live-keyed' in ln else None)
    return ph, slow, p2

def normalize(out, err):
    keep = [l for l in (out + '\n' + err).splitlines()
            if l.strip() and not l.startswith('PHASE') and not l.startswith('leanchecker two-pass:')]
    return '\n'.join(keep)

def finish(rundir, results, kv):
    try:
        part = json.load(open(os.path.join(rundir, 'partial.json')))
    except OSError:   # measure.py itself was killed (e.g. the whole scope was stopped): record a failed run
        part = {'exit': None, 'signal': 9, 'wall_s': None, 'user_s': None, 'sys_s': None, 'maxrss_mib': None,
                'cg_peak_anon_mib': None, 'cg_peak_current_mib': None, 'rss_anon_peak_mib': None, 'oom_kill': None,
                'rchar': 0, 'read_bytes': 0, 'measure_lost': True}
        for fn in ('stdout.txt', 'stderr.txt', 'timeline.jsonl'):
            if not os.path.exists(os.path.join(rundir, fn)): open(os.path.join(rundir, fn), 'w').close()
    out =open(os.path.join(rundir, 'stdout.txt'), errors='replace').read()
    err = open(os.path.join(rundir, 'stderr.txt'), errors='replace').read()
    ph, slow, p2 = parse_stderr(err)
    norm = normalize(out, err)
    rc, sig = part['exit'], part['signal']
    if part.get('oom_kill') or sig == 9 or rc == 137:   # 137: `timeout --signal=KILL` child killed
        verdict = 'oom' if part.get('oom_kill') else 'killed'
        # the scope's memory.events vanishes with the scope, so a fast OOM kill can be missed by the sampler:
        # a SIGKILL with memory.current at >= 95 % of the cap is classed as oom (marked oom_inferred)
        cap = float(kv.get('cap_mb') or 0); curpk = part.get('cg_peak_current_mib') or 0
        if verdict == 'killed' and cap and curpk >= 0.95 * cap:
            verdict = 'oom'; part['oom_inferred'] = True
    elif rc == 0 and 'accepts the solution' in out and 'rejects' not in out:
        verdict = 'accept'
    elif rc == 1 and re.search(r'rejects the solution|uncaught exception', norm):
        verdict = 'reject'   # a crash (127, 134, 139, ...) or a silent exit 1 is 'other', never a valid rejection
    else:
        verdict = 'other'
    vline = next((l for l in norm.splitlines() if re.search(r'accepts|rejects|uncaught|error', l)), norm[:200])
    # memory at the end of the first phase (parse_end / pass1_end) and peaks per phase, from the timeline
    tl = [json.loads(l) for l in open(os.path.join(rundir, 'timeline.jsonl'))]
    anon = [(s['t'], (s['anon'] or 0) / 2**20) for s in tl if s.get('anon') is not None]
    first = ph.get('pass1_end_s') or ph.get('parse_end_s')
    def at(t): return round(min(anon, key=lambda x: abs(x[0] - t))[1]) if (t is not None and anon) else None
    def peak(a, b):
        v = [m for t, m in anon if a <= t <= b]; return round(max(v)) if v else None
    r = {'schema': 'riemann-compact/result/1'}
    r.update(kv)
    r.update(part)
    r.update({'verdict': verdict, 'verdict_line': vline[:300], 'out_norm_sha256': hashlib.sha256(norm.encode()).hexdigest(),
              'phases': ph, 'slow_decls_top': sorted(slow, reverse=True)[:10],
              'anon_at_first_phase_end_mib': at(first),
              'peak_anon_first_phase_mib': peak(0, first) if first else None,
              'peak_anon_after_first_phase_mib': peak(first, 1e9) if first else None,
              'p2': p2})
    # input identity: before == after == expected (if given)
    sb, sa, se = kv.get('input_sha256_before'), kv.get('input_sha256_after'), kv.get('input_sha256_expected')
    r['input_identity_ok'] = bool(sb) and sb == sa and (not se or se == sb)
    # two-pass must stream (when the config is a two-pass config) and its counts must match the input's
    if kv.get('config', '').startswith('p2'):
        ok = p2.get('path') == 'streaming'
        for k, ek in (('decl_lines', 'expect_decls'), ('exprs', 'expect_exprs')):
            if kv.get(ek): ok = ok and p2.get(k) == int(kv[ek])
        if kv.get('expect_exprs') and p2.get('lastuse_bytes') is not None:
            ok = ok and p2['lastuse_bytes'] == 4 * int(kv['expect_exprs'])
        r['p2_streamed_ok'] = ok
    with open(results, 'a', newline='\n') as f:
        f.write(json.dumps(r, sort_keys=True) + '\n')
    print(f"{kv.get('label')}: {verdict} exit={rc} sig={sig} wall={part['wall_s']}s cg_anon={part['cg_peak_anon_mib']}MiB "
          f"maxrss={part['maxrss_mib']}MiB first_phase={first} p2={p2.get('path')} input_ok={r['input_identity_ok']}"
          + (f" p2_ok={r.get('p2_streamed_ok')}" if 'p2_streamed_ok' in r else '') + f" | {vline[:110]}")

if __name__ == '__main__':
    if sys.argv[1] == 'run':
        a = sys.argv[3:]; unit = cap = None
        if a[0] == '--scope-unit': unit, cap, a = a[1], a[3], a[4:]   # --scope-unit U --cap MB -- CMD
        assert a[0] == '--'
        sys.exit(0 if run(sys.argv[2], a[1:], unit, cap) is not None else 1)
    elif sys.argv[1] == 'finish':
        kv = dict(a.split('=', 1) for a in sys.argv[4:])
        finish(sys.argv[2], sys.argv[3], kv)
    else:
        sys.exit(__doc__)
