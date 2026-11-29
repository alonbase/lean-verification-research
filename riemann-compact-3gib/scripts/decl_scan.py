#!/usr/bin/env python3
"""T5: one offline pass over the compact export (no leanchecker run).

Re-derives, from the file alone, what the two-pass reader (src/LeanExport/Parse.lean @41009f630f)
computes, so that the declarations at the memory peak can be placed in the file:
  * pass 1's last-use table: lastUse[e] = index of the declaration line at or after e's last
    textual reference (scanExpr / useExpr1 / pushU32 / scanDecl), and
  * pass 2's live-keyed table size: e is live from its binding until the declaration line
    lastUse[e] has been replayed (addExprTP / getExprTP / releaseQueued / streamItems).
Validation: the totals must equal the counters the prototype printed on the full file
(93,313,601 expressions, 204,583 declaration lines, peak_live 1,337,501).

Output: a TSV with one row per declaration line (index, line number, byte offset of the line's
end, kind, expressions bound so far, new expression lines since the previous declaration line,
live-table size while this line is replayed, name), and a JSON summary.

Usage: python3 decl_scan.py EXPORT.ndjson OUT.tsv OUT.json
"""
import array, json, re, sys, time

DECL = (b'{"axiom":', b'{"def":', b'{"thm":', b'{"opaque":', b'{"quot":', b'{"inductive":')
REF = re.compile(rb'"(?:arg|fn|body|type|value|struct)":(\d+)')
KIND = re.compile(rb'^\{"(?:ie":\d+,")?([A-Za-z]+)"')
NOREF = {b'bvar', b'sort', b'const', b'natVal', b'strVal'}


def main():
    path, out_tsv, out_json = sys.argv[1:4]
    t0 = time.time()
    lastUse = array.array('I')
    seg_end = array.array('Q')   # expressions bound before declaration line c is replayed
    d_line = array.array('Q'); d_off = array.array('Q')
    d_kind = []; d_name = array.array('q')
    npre = {}; nlab = {}
    cur = 0; nexpr = 0; lineno = 0; off = 0; bad_ref = 0
    with open(path, 'rb', buffering=1 << 22) as f:
        for line in f:
            lineno += 1
            off += len(line)
            if lineno == 1:
                continue
            if line.startswith(b'{"in":'):
                o = json.loads(line)
                i = o['in']
                if 'str' in o:
                    npre[i] = o['str']['pre']; nlab[i] = o['str']['str']
                else:
                    npre[i] = o['num']['pre']; nlab[i] = str(o['num']['i'])
                continue
            if line.startswith(b'{"il":'):
                continue
            if line.startswith(DECL):
                o = json.loads(line)
                (kind, d), = o.items()
                if kind == 'inductive':
                    ex = [t['type'] for t in d['types']] + [c['type'] for c in d['ctors']]
                    for r in d['recs']:
                        ex.append(r['type'])
                        ex += [rule['rhs'] for rule in r['rules']]
                    nm = d['types'][0]['name'] if d['types'] else None
                    members = len(d['types']) + len(d['ctors']) + len(d['recs'])
                else:
                    ex = [d['type']] + ([d['value']] if 'value' in d else [])
                    nm = d['name']; members = 1
                for e in ex:
                    if e < nexpr:
                        lastUse[e] = cur
                    else:
                        bad_ref += 1
                if members == 0:
                    continue   # declares nothing: not a declaration line (scanDecl)
                seg_end.append(nexpr); d_line.append(lineno); d_off.append(off)
                d_kind.append(kind); d_name.append(-1 if nm is None else nm)
                cur += 1
                continue
            # expression line
            m = KIND.match(line)
            k = m.group(1) if m else b'?'
            if k == b'mdata':
                o = json.loads(line)
                refs = [o['mdata']['expr']]
            elif k in NOREF:
                refs = ()
            else:
                refs = [int(x) for x in REF.findall(line)]
            for e in refs:
                if e < nexpr:
                    lastUse[e] = cur
                else:
                    bad_ref += 1
            lastUse.append(cur)
            nexpr += 1
    t_scan = time.time() - t0
    # pass-2 live-table simulation
    cnt = array.array('I', bytes(4 * (cur + 1)))
    live = 0; peak = 0; peak_c = -1; e = 0
    live_step = array.array('I')
    # distance (in declaration lines) from an id's binding segment to its last use: how small a
    # relative last-use encoding could be
    BK = [(0, 0), (1, 1), (2, 15), (16, 255), (256, 65535), (65536, 1 << 40)]
    dist = [0] * len(BK)
    for c in range(cur):
        end = seg_end[c]
        while e < end:
            lu = lastUse[e]
            d = lu - c
            for bi, (lo, hi) in enumerate(BK):
                if d <= hi:
                    dist[bi] += 1
                    break
            cnt[lu] += 1
            live += 1
            if live > peak:
                peak = live; peak_c = c
            e += 1
        live_step.append(live)
        live -= cnt[c]
    trailing = nexpr - e
    live_at_end = live + trailing

    def name(i):
        parts = []
        while i and i in nlab:
            parts.append(nlab[i]); i = npre[i]
        return '.'.join(reversed(parts)) if parts else '?'

    with open(out_tsv, 'w', encoding='utf-8', newline='\n') as w:
        w.write('decl\tline\tbyte_end\tkind\texprs_bound\tnew_exprs\tlive_during_step\tname\n')
        prev = 0
        for c in range(cur):
            w.write(f'{c}\t{d_line[c]}\t{d_off[c]}\t{d_kind[c]}\t{seg_end[c]}\t{seg_end[c] - prev}\t'
                    f'{live_step[c]}\t{name(d_name[c]) if d_name[c] >= 0 else "?"}\n')
            prev = seg_end[c]
    S = {"file_bytes": off, "lines": lineno, "names": len(nlab), "exprs": nexpr, "decl_lines": cur,
         "lastuse_bytes": 4 * nexpr, "bad_forward_refs": bad_ref, "peak_live": peak,
         "peak_live_at_decl": peak_c, "peak_live_decl_name": name(d_name[peak_c]) if peak_c >= 0 else None,
         "live_at_end": live_at_end,
         "lastuse_distance_hist": {f"{lo}-{hi if hi < (1 << 40) else 'inf'}": n for (lo, hi), n in zip(BK, dist)},
         "scan_s": round(t_scan, 1), "total_s": round(time.time() - t0, 1),
         "expect": {"exprs": 93313601, "decl_lines": 204583, "peak_live": 1337501, "lastuse_bytes": 373254404}}
    S["validated"] = (nexpr == 93313601 and cur == 204583 and peak == 1337501 and live_at_end == 0)
    json.dump(S, open(out_json, 'w', encoding='utf-8', newline='\n'), indent=1, ensure_ascii=False)
    print(json.dumps(S))


if __name__ == '__main__':
    main()
