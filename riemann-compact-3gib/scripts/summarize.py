"""Table of riemann-compact result lines (research only).

usage: python3 -I summarize.py RESULTS.jsonl [--stage STAGE]
One row per run, then medians per (stage, input, config, cap) over runs that did not fail by memory.
Memory columns: cgroup anon peak (sampled every ~0.1 s, a lower bound), max RSS of the largest child
(getrusage; includes file-backed pages such as libleanshared.so), RssAnon summed over the process tree.
"""
import collections, json, os, statistics, sys

args = sys.argv[1:]
rows = [json.loads(l) for l in open(args[0]) if l.strip()]
if '--stage' in args:
    st = args[args.index('--stage') + 1]; rows = [r for r in rows if r.get('stage') == st]
def g(r, *ks):
    for k in ks:
        r = (r or {}).get(k) if isinstance(r, dict) else None
    return r
hdr = ['label', 'stage', 'config', 'cap', 'input', 'verdict', 'exit', 'wall_s', 'user_s', 'cg_anon', 'maxrss', 'rss_anon',
       'phase1_end_s', 'anon@phase1', 'replay_end_s', 'p2', 'input_ok', 'read_GB']
print(' | '.join(hdr))
for r in rows:
    ph = r.get('phases', {})
    print(' | '.join(str(x) for x in [
        r['label'], r.get('stage'), r['config'], r.get('cap_mb'), os.path.basename(r['input_path']), r['verdict'], r['exit'],
        r['wall_s'], r['user_s'], r['cg_peak_anon_mib'], r['maxrss_mib'], r['rss_anon_peak_mib'],
        ph.get('pass1_end_s', ph.get('parse_end_s')), r.get('anon_at_first_phase_end_mib'), ph.get('replay_end_s'),
        g(r, 'p2', 'path'), r.get('input_identity_ok'), round(r.get('rchar', 0) / 1e9, 2)]))
grp = collections.OrderedDict()
for r in rows:
    if r['verdict'] in ('oom', 'killed'): continue
    grp.setdefault((r.get('stage'), os.path.basename(r['input_path']), r['config'], r.get('cap_mb')), []).append(r)
print('\nmedians: stage | input | config | cap | n | wall_s | user_s | cg_anon MiB | maxrss MiB | phase1_end_s')
for k, rs in grp.items():
    med = lambda f: statistics.median([f(r) for r in rs if f(r) is not None] or [float('nan')])
    print(' | '.join(map(str, k)) + f" | {len(rs)} | {med(lambda r: r['wall_s']):.1f} | {med(lambda r: r['user_s']):.1f} | "
          f"{med(lambda r: r['cg_peak_anon_mib']):.0f} | {med(lambda r: r['maxrss_mib']):.0f} | "
          f"{med(lambda r: r.get('phases', {}).get('pass1_end_s', r.get('phases', {}).get('parse_end_s'))):.2f}")
