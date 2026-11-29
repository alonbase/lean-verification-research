#!/usr/bin/env python3
"""T5: join the offline scan (decl_scan.py) with the timeline analysis (peak_timeline.py).

Writes decl_index_peak.tsv: the scan rows of the slow declarations named in peak_timeline.json
(top by window maximum and by rise, all runs) plus 5 rows on each side of the peak declaration, and
prints the derived figures used in PEAK_ANALYSIS.md. Refuses to run unless the scan validated.
Usage: python scan_post.py decl_scan.json decl_index.tsv peak_timeline.json OUT.tsv OUT.json
"""
import json, sys

PEAK = 'span_range_crysComparison_pull_eq_top'


def main():
    sj, tsv, pj, out_tsv, out_json = sys.argv[1:6]
    S = json.load(open(sj, encoding='utf-8'))
    assert S['validated'], 'scan did not validate against the prototype counters'
    rows = []
    with open(tsv, encoding='utf-8') as f:
        hdr = f.readline().rstrip('\n').split('\t')
        for l in f:
            rows.append(dict(zip(hdr, l.rstrip('\n').split('\t'))))
    P = json.load(open(pj, encoding='utf-8'))
    names = set()
    for r in P:
        for k in ('top_by_max', 'top_by_rise'):
            for p in r.get(k, []):
                names.add(p['name'])
        if 'last_completed_slow_decl' in r:
            names.add(r['last_completed_slow_decl']['name'])
    names.add(PEAK)
    idx = {r['name']: i for i, r in enumerate(rows)}
    pk = [i for i, r in enumerate(rows) if r['name'] == PEAK]
    assert len(pk) == 1, pk
    pk = pk[0]
    keep = set(range(max(0, pk - 5), min(len(rows), pk + 6)))
    keep |= {idx[n] for n in names if n in idx}
    with open(out_tsv, 'w', encoding='utf-8', newline='\n') as w:
        w.write('\t'.join(hdr) + '\n')
        for i in sorted(keep):
            w.write('\t'.join(rows[i][h] for h in hdr) + '\n')
    r = rows[pk]
    total = S['exprs']
    bound = int(r['exprs_bound'])
    live = int(r['live_during_step'])
    # buckets never shrink: size them for the largest live count reached up to this step
    # (exact when the run's peak_live came earlier; otherwise a lower bound)
    reach = S['peak_live'] if S['peak_live_at_decl'] <= pk else live
    buckets = 8
    while reach * 4 // 3 > buckets:   # expandIfNecessary: numBucketsForCapacity size = size*4/3
        buckets *= 2
    D = {
        'peak_decl': PEAK, 'decl_index': int(r['decl']), 'decl_lines': S['decl_lines'],
        'decl_fraction': round(int(r['decl']) / S['decl_lines'], 4),
        'line': int(r['line']), 'byte_end': int(r['byte_end']), 'byte_fraction': round(int(r['byte_end']) / S['file_bytes'], 4),
        'exprs_bound_at_step': bound, 'expr_fraction_bound': round(bound / total, 4),
        'new_expr_lines_of_this_decl_line': int(r['new_exprs']),
        'live_ids_during_step': live, 'peak_live': S['peak_live'],
        'live_table_structure_mib_at_step_est': round((live * 32 + buckets * 8) / 2 ** 20, 1),
        'buckets_at_step_est': buckets,
        'lastuse_table_mib': round(4 * total / 2 ** 20, 1),
        'lastuse_prefix_freeable_mib_at_step': round(4 * bound / 2 ** 20, 1),
        'lastuse_suffix_needed_mib_at_step': round(4 * (total - bound) / 2 ** 20, 1),
        'lastuse_in_live_entries_mib_at_step': round(4 * live / 2 ** 20, 1),
        'lastuse_distance_hist': S.get('lastuse_distance_hist'),
        'peak_live_at_decl': S['peak_live_at_decl'], 'peak_live_decl_name': S['peak_live_decl_name'],
    }
    # the largest new-expression counts among all declaration lines, for comparison
    big = sorted(rows, key=lambda x: -int(x['new_exprs']))[:10]
    D['largest_new_expr_lines'] = [(b['name'], int(b['new_exprs']), int(b['decl'])) for b in big]
    D['rank_of_peak_decl_by_new_exprs'] = 1 + sum(1 for x in rows if int(x['new_exprs']) > int(r['new_exprs']))
    json.dump(D, open(out_json, 'w', encoding='utf-8', newline='\n'), indent=1, ensure_ascii=False)
    print(json.dumps(D, indent=1, ensure_ascii=False))


if __name__ == '__main__':
    main()
