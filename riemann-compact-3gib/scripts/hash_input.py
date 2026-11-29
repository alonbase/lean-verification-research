"""Input identity for exports (research only). One sequential read per file.

usage: python3 -I hash_input.py sha FILE            -> prints the sha256 of the whole file
       python3 -I hash_input.py hashes FILE...       -> one JSON line per file: bytes, sha256, body_sha256
       python3 -I hash_input.py full FILE...         -> one JSON line per file:
   bytes, sha256 (whole file), body_sha256 (everything after the first newline, i.e. without the metadata
   line), the metadata line, line counts by kind (names `in`, levels `il`, expressions `ie`, metadata,
   declaration lines = everything else; same rule as checker/counts.sh), and whether the `in`/`il`/`ie` ids
   are dense and in file order per kind (each id = previous id of its kind + 1; first ids recorded).
   Declaration order (no forward constant references) is NOT checked here: the two-pass reader's pass 1
   decides that and logs it.
"""
import hashlib, json, re, sys

ID = {k: (re.compile(rb'^\{"' + k + rb'":(\d+)'), re.compile(rb'"' + k + rb'":(\d+)\}$')) for k in (b'in', b'il', b'ie')}

def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 24), b''): h.update(b)
    return h.hexdigest()

def full(path, counts=True):
    hf, hb = hashlib.sha256(), hashlib.sha256()
    cnt = {'in': 0, 'il': 0, 'ie': 0, 'meta': 0, 'decl': 0}
    last = {'in': None, 'il': None, 'ie': None}; first = dict(last); bad = {'in': 0, 'il': 0, 'ie': 0}
    meta = None; nbytes = 0; rest = b''; seen_nl = False
    with open(path, 'rb') as f:
        for blk in iter(lambda: f.read(1 << 24), b''):
            nbytes += len(blk); hf.update(blk)
            if seen_nl:
                hb.update(blk)
            else:
                i = blk.find(b'\n')
                if i >= 0: seen_nl = True; hb.update(blk[i + 1:])
            if not counts: continue
            data = rest + blk; lines = data.split(b'\n'); rest = lines.pop()
            for ln in lines:
                if ln.startswith(b'{"meta"'):
                    cnt['meta'] += 1; meta = meta or ln[:400].decode(errors='replace'); continue
                for k, (a, b) in ID.items():
                    m = a.match(ln) or b.search(ln)
                    if m:
                        ks = k.decode(); cnt[ks] += 1; v = int(m.group(1))
                        if last[ks] is None: first[ks] = v
                        elif v != last[ks] + 1: bad[ks] += 1
                        last[ks] = v
                        break
                else:
                    cnt['decl'] += 1
    if rest: cnt['decl'] += 1   # unterminated last line
    if not counts:
        return {'path': path, 'bytes': nbytes, 'sha256': hf.hexdigest(), 'body_sha256': hb.hexdigest()}
    return {'path': path, 'bytes': nbytes, 'sha256': hf.hexdigest(), 'body_sha256': hb.hexdigest(), 'meta': meta,
            'counts': cnt, 'first_ids': first, 'last_ids': last, 'ids_out_of_sequence': bad,
            'ids_dense_in_order': all(v == 0 for v in bad.values()), 'ends_with_newline': rest == b''}

if __name__ == '__main__':
    if sys.argv[1] == 'sha':
        print(sha(sys.argv[2]))
    elif sys.argv[1] in ('full', 'hashes'):
        for p in sys.argv[2:]:
            print(json.dumps(full(p, counts=sys.argv[1] == 'full')), flush=True)
    else:
        sys.exit(__doc__)
