#!/usr/bin/env python3
"""T5 peak analysis over EXISTING p2 run data (no new runs).

Aligns each run's 0.1 s cgroup timeline (timeline.jsonl, from measure.py: t = seconds since the
measurer started the scope) with the leanchecker PHASE markers in stderr.txt
(`PHASE slow_decl ms=<dur> end_ms=<t since leanchecker t0>`; only declaration lines whose replay
took >= 250 ms are logged, see src/LeanChecker.lean:99-101 @41009f630f).

Clock offset: leanchecker's t0 is taken after the scope and the Lean runtime start, so
end_ms/1000 = t - delta with 0 <= delta <= wall_s - postcheck_end_s (measured per passing run,
reported). Windows are taken as [end - dur, end] in leanchecker time, shifted by delta.

Usage: python peak_timeline.py [--package] <data dir> <out.json> <out.md>
  <data dir> is the riemann-compact experiment directory, or with --package the reproduction package.
"""
import json, os, re, sys, statistics

MiB = 2 ** 20
RUNS = [  # (label, run dir in the riemann-compact layout, run dir in the package layout)
    ("full-p2-r1 cap4500", "full/runs/full-p2-r1", "runs/full-p2-r1-cap4500"),
    ("s2a-p2 cap4500", "runs-compact-solution-20261128-2101/runs/compact-solution-p2-r1", "runs/s2a-p2-r1-cap4500"),
    ("s2b-p2 cap4500", "runs-compact-solution-20261128-2334/runs/compact-solution-p2-r1", "runs/s2b-p2-r1-cap4500"),
    ("lad-p2 cap3584", "ladder-p2/runs/lad-p2-3584", "runs/lad-p2-3584"),
    ("lad-p2 cap3072 (host loaded)", "ladder-p2/runs/lad-p2-3072", "runs/lad-p2-3072-loaded"),
    ("clean-p2 cap3072", "clean-p2-3072/runs/lad-p2-3072", "runs/clean-lad-p2-3072"),
    ("lad-p2 cap2800 OOM", "ladder-p2/runs/lad-p2-2800", "runs/lad-p2-2800"),
    ("lad-p2 cap2560 OOM", "ladder-p2/runs/lad-p2-2560", "runs/lad-p2-2560"),
    ("prefix-1G p2 cap4500", "runs-compact-prefix-1024M-20261129-0436/runs/compact-prefix-1024M-p2-r1", "runs/prefix-1024M-p2"),
    ("prefix-2G p2 cap4500", "runs-compact-prefix-2048M-20261129-0455/runs/compact-prefix-2048M-p2-r1", "runs/prefix-2048M-p2"),
]
# one-pass runs on the 2 GB prefix (no slow_decl markers): largest anon rises during replay
ONEPASS = [
    ("prefix-2G base cap4500", "runs-compact-prefix-2048M-20261129-0455/runs/compact-prefix-2048M-base-r1", "runs/prefix-2048M-base"),
    ("prefix-2G idt cap4500", "runs-compact-prefix-2048M-20261129-0455/runs/compact-prefix-2048M-idt-r1", "runs/prefix-2048M-idt"),
    ("prefix-2G p1 cap4500", "runs-compact-prefix-2048M-20261129-0455/runs/compact-prefix-2048M-p1-r1", "runs/prefix-2048M-p1"),
    ("prefix-2G p2 cap4500", "runs-compact-prefix-2048M-20261129-0455/runs/compact-prefix-2048M-p2-r1", "runs/prefix-2048M-p2"),
]
PKG = False
SLOW = re.compile(r"^PHASE slow_decl ms=(\d+) end_ms=(\d+) name=\(some (.*)\)$")
PH = re.compile(r"^PHASE (\w+) ms=(\d+)$")


def rd(entry):
    return entry[2] if PKG else entry[1]


def load(base, rdir):
    T = []
    with open(os.path.join(base, rdir, "timeline.jsonl")) as f:
        for l in f:
            x = json.loads(l)
            T.append((x["t"], x["anon"] / MiB, x.get("file", 0) / MiB))
    slow, ph = [], {}
    with open(os.path.join(base, rdir, "stderr.txt"), encoding="utf-8") as f:
        for l in f:
            l = l.rstrip("\n")
            m = SLOW.match(l)
            if m:
                d, e = int(m[1]) / 1000, int(m[2]) / 1000
                slow.append({"name": m[3], "dur_s": d, "end_s": e, "start_s": e - d})
                continue
            m = PH.match(l)
            if m:
                ph[m[1]] = int(m[2]) / 1000
    part = json.load(open(os.path.join(base, rdir, "partial.json")))
    return T, slow, ph, part


def anon_at(T, t):
    """last sample at or before t (sampled value)"""
    best = T[0][1]
    for (tt, a, _) in T:
        if tt > t:
            break
        best = a
    return best


def window(T, a, b):
    return [x for x in T if a <= x[0] <= b]


def main():
    global PKG
    args = sys.argv[1:]
    if args and args[0] == "--package":
        PKG = True; args = args[1:]
    base, out_json, out_md = args[:3]
    res = []
    for entry in RUNS:
        label, rdir = entry[0], rd(entry)
        T, slow, ph, part = load(base, rdir)
        # the process-exit drop: the last sample is taken after the kill/exit
        wall = part["wall_s"]
        delta_max = (wall - ph["postcheck_end"]) if "postcheck_end" in ph else None
        live = T[:-1] if T[-1][1] < 0.8 * max(x[1] for x in T) else T  # drop post-kill sample
        pk = max(live, key=lambda x: x[1])
        r = {"label": label, "wall_s": wall, "exit": part.get("exit"),
             "signal": part.get("signal"), "cg_peak_anon_mib": part.get("cg_peak_anon_mib"),
             "pass1_end_s": ph.get("pass1_end"), "replay_end_s": ph.get("replay_end"),
             "postcheck_end_s": ph.get("postcheck_end"), "delta_max_s": delta_max,
             "n_slow": len(slow), "peak_t": pk[0], "peak_anon_mib": round(pk[1], 1),
             "last_sample_t": live[-1][0], "last_sample_anon": round(live[-1][1], 1)}
        # pass-2 floor: anon just before pass 2 starts streaming, and min anon after pass1_end+5s
        if ph.get("pass1_end"):
            p1 = ph["pass1_end"]
            r["anon_at_pass1_end"] = round(anon_at(T, p1), 1)
            w = window(live, p1, p1 + 30)
            r["min_anon_first30s_pass2"] = round(min(x[1] for x in w), 1) if w else None
            w1 = window(live, 0, p1)
            r["peak_anon_pass1"] = round(max(x[1] for x in w1), 1)
        # which slow decl window contains the peak (with offset 0 .. delta_max)
        dm = delta_max if delta_max is not None else 0.6
        cont = [s for s in slow if s["start_s"] - 0.2 <= pk[0] <= s["end_s"] + dm + 0.2]
        r["peak_in_decl"] = cont[0]["name"] if cont else None
        # per slow decl memory profile (offset: use delta = dm/2, +-dm/2)
        d = dm / 2
        prof = []
        for s in slow:
            a, b = s["start_s"] + d, s["end_s"] + d
            w = window(live, a, b)
            if not w:
                continue
            pre = anon_at(T, a - 0.15)
            mx = max(x[1] for x in w)
            post = anon_at(T, b + 1.0)
            prof.append({**s, "pre": round(pre, 1), "max": round(mx, 1),
                         "rise": round(mx - pre, 1), "post": round(post, 1),
                         "t_of_max": max(w, key=lambda x: x[1])[0]})
        prof.sort(key=lambda p: -p["max"])
        r["top_by_max"] = prof[:12]
        r["top_by_rise"] = sorted(prof, key=lambda p: -p["rise"])[:12]
        # floor: running minimum of anon over 60 s bins in pass 2
        if ph.get("pass1_end"):
            fl = []
            t = ph["pass1_end"] + 30
            end = live[-1][0]
            while t < end:
                w = window(live, t, t + 60)
                if w:
                    fl.append((round(t), round(min(x[1] for x in w), 1)))
                t += 60
            r["floor_60s"] = fl
            # floor around the peak: min anon in the 120 s before the peak decl started
            if cont:
                s0 = cont[0]["start_s"]
                w = window(live, s0 - 120, s0)
                r["floor_before_peak_decl"] = round(min(x[1] for x in w), 1) if w else None
                r["anon_at_peak_decl_start"] = round(anon_at(T, s0 + d - 0.15), 1)
                r["peak_decl"] = cont[0]
        # OOM runs: last completed slow decl, slope at the kill
        if part.get("signal") == 9:
            last = slow[-1]
            r["last_completed_slow_decl"] = last
            r["seconds_from_last_slow_end_to_kill"] = round(live[-1][0] - last["end_s"], 2)
            w = window(live, live[-1][0] - 5, live[-1][0])
            r["anon_slope_last5s_mib_per_s"] = round((w[-1][1] - w[0][1]) / (w[-1][0] - w[0][0]), 1)
            r["anon_at_last_slow_end"] = round(anon_at(T, last["end_s"] + d), 1)
            r["file_at_kill_mib"] = round(live[-1][2], 1)
        res.append(r)
    # for each OOM run, the next slow decl in the passing runs after its last completed one
    names_by_run = {}
    for entry in RUNS:
        _, slow, _, _ = load(base, rd(entry))
        names_by_run[entry[0]] = [s for s in slow]
    for r in res:
        if r.get("signal") == 9:
            nm = r["last_completed_slow_decl"]["name"]
            nxt = {}
            for lab, sl in names_by_run.items():
                if "OOM" in lab or "prefix" in lab:
                    continue
                idx = [i for i, s in enumerate(sl) if s["name"] == nm]
                if idx and idx[0] + 1 < len(sl):
                    s = sl[idx[0] + 1]
                    nxt[lab] = {"name": s["name"], "dur_s": s["dur_s"],
                                "gap_from_prev_end_s": round(s["end_s"] - sl[idx[0]]["end_s"], 3)}
            r["next_slow_decl_in_passing_runs"] = nxt
    # overlay: anon against time since the end of the last slow decl before the peak decl
    # (hasCrysComparison_chart in every full-file run), passing clean run vs both OOM runs
    overlay = {}
    for entry in RUNS:
        if "prefix" in entry[0]:
            continue
        T, slow, ph, part = load(base, rd(entry))
        ce = [s for s in slow if s["name"] == "hasCrysComparison_chart"]
        if not ce:
            continue
        ce = ce[0]["end_s"]
        cr = {}
        for thr in (1500, 2000, 2554, 2790, 3000):
            c = [t for (t, a, _) in T if t > ce and a >= thr]
            cr[str(thr)] = round(c[0] - ce, 2) if c else None
        live = T[:-1] if T[-1][1] < 0.8 * max(x[1] for x in T) else T
        overlay[entry[0]] = {"chart_end_s": ce, "first_t_since_chart_end_at_or_above_mib": cr,
                             "last_sample_since_chart_end_s": round(live[-1][0] - ce, 2),
                             "min_anon_0_to_3s_after_chart_end": round(min(a for (t, a, _) in T if ce <= t <= ce + 3), 1)}
    onepass = {}
    for entry in ONEPASS:
        T, slow, ph, part = load(base, rd(entry))
        st = ph.get("parse_end", ph.get("pass1_end", 0)) + 2
        cand = []
        for i, (t, a, _) in enumerate(T):
            if t < st:
                continue
            w = [x[1] for x in T[max(0, i - 400):i] if x[0] >= t - 40]
            if w:
                cand.append((a - min(w), t, a, min(w)))
        cand.sort(reverse=True)
        top = []
        for c in cand:
            if all(abs(c[1] - o[1]) > 60 for o in top):
                top.append(c)
            if len(top) >= 4:
                break
        onepass[entry[0]] = {"peak_anon_mib": round(max(x[1] for x in T), 1),
                             "largest_40s_rises_after_parse": [{"rise": round(r), "t": round(t), "anon": round(a), "low": round(lo)} for r, t, a, lo in top]}
    res.append({"overlay_since_hasCrysComparison_chart": overlay, "onepass_2G_rises": onepass})
    json.dump(res, open(out_json, "w", newline="\n", encoding="utf-8"), indent=1, ensure_ascii=False)
    # markdown summary
    L = ["# peak_timeline output (generated by analysis/peak_timeline.py; data: existing p2 runs)", ""]
    L.append("| run | exit/sig | wall s | pass1_end s | peak anon MiB | at t s | peak inside decl | anon at offset-corrected decl start (unstable: falls either side of a ~160 MiB dip; see the overlay's min) | floor (min, 120 s before) | delta_max s |")
    L.append("|---|---|---|---|---|---|---|---|---|---|")
    runs_only = [r for r in res if "label" in r]
    for r in runs_only:
        L.append(f"| {r['label']} | {r['exit']}/{r['signal']} | {r['wall_s']} | {r.get('pass1_end_s')} | {r['peak_anon_mib']} | {r['peak_t']} | {r.get('peak_in_decl')} | {r.get('anon_at_peak_decl_start')} | {r.get('floor_before_peak_decl')} | {r.get('delta_max_s')} |")
    L.append("")
    ex = res[-1]
    L.append("## Overlay: seconds after the end of hasCrysComparison_chart until anon first reaches a level")
    for k, v in ex["overlay_since_hasCrysComparison_chart"].items():
        L.append(f"- {k}: {v['first_t_since_chart_end_at_or_above_mib']}; last sample at +{v['last_sample_since_chart_end_s']} s; min anon in the first 3 s {v['min_anon_0_to_3s_after_chart_end']} MiB")
    L.append("")
    L.append("## 2 GB prefix, all four readers: largest anon rises within 40 s after the parse (MiB)")
    for k, v in ex["onepass_2G_rises"].items():
        L.append(f"- {k}: peak {v['peak_anon_mib']}; " + "; ".join(f"+{x['rise']} to {x['anon']} at {x['t']} s" for x in v["largest_40s_rises_after_parse"]))
    L.append("")
    for r in runs_only:
        L.append(f"## {r['label']}")
        L.append(f"- anon at pass1_end {r.get('anon_at_pass1_end')} MiB; pass-1 peak {r.get('peak_anon_pass1')} MiB; min in first 30 s of pass 2 {r.get('min_anon_first30s_pass2')} MiB")
        if r.get("signal") == 9:
            L.append(f"- killed; last sample t={r['last_sample_t']} anon={r['last_sample_anon']} MiB, file={r['file_at_kill_mib']} MiB; slope last 5 s {r['anon_slope_last5s_mib_per_s']} MiB/s")
            L.append(f"- last completed slow decl: {r['last_completed_slow_decl']['name']} (end {r['last_completed_slow_decl']['end_s']} s); kill {r['seconds_from_last_slow_end_to_kill']} s later; anon then {r['anon_at_last_slow_end']} MiB")
            for lab, n in r["next_slow_decl_in_passing_runs"].items():
                L.append(f"  - next slow decl in {lab}: {n['name']} ({n['dur_s']} s; ends {n['gap_from_prev_end_s']} s after)")
        L.append("- top slow decls by max anon in window: " + "; ".join(
            f"{p['name']} max {p['max']} (pre {p['pre']}, rise {p['rise']}, {p['dur_s']} s, end {p['end_s']})" for p in r["top_by_max"][:6]))
        L.append("- top by rise: " + "; ".join(
            f"{p['name']} +{p['rise']} (pre {p['pre']}, {p['dur_s']} s)" for p in r["top_by_rise"][:6]))
        if r.get("floor_60s"):
            L.append("- floor (min anon per 60 s bin), every 5th bin: " + ", ".join(f"{t}s:{a}" for t, a in r["floor_60s"][::5]))
        L.append("")
    open(out_md, "w", newline="\n", encoding="utf-8").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
