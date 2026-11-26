"""Renumber the ids of a lean4export NDJSON (format 3.1.0) file without changing its meaning.

usage: python3 -I renumber.py MODE SEED IN OUT
  MODE perm : a random bijection of the defined ids of each kind (name/level 0 stay 0).
              Line order is unchanged, so ids arrive out of order; define-before-use holds.
  MODE gap  : id -> 3*id + 7 for every id except name/level 0: increasing, never dense.
  MODE big  : id -> id + 2**40 for every id except name/level 0: huge, increasing.
  MODE rev  : ids reversed within each kind (exprs: max - id; names/levels: max + 1 - id, 0 kept), so ids
              arrive in decreasing order and the dense prefix only appears with the last definition.
The file is streamed (read twice); only `perm` keeps a table of ids in memory.
Only the fields listed below are treated as references; everything else is copied verbatim.
"""
import json, random, sys

N_KEYS = {"name", "induct", "ctor", "typeName", "pre", "param"}
NL_KEYS = {"levelParams", "all"}            # lists of name ids
E_KEYS = {"type", "value", "rhs", "fn", "arg", "body", "struct", "expr"}
L_KEYS = {"succ", "sort"}
LL_KEYS = {"max", "imax", "us"}
SKIP = {"data", "hints", "lit", "binderInfo"}   # payloads, never references

def main():
    mode, seed, src, dst = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    def body():
        with open(src, encoding="utf-8") as f:
            next(f)
            for ln in f:
                yield ln
    ids = {"in": [], "il": [], "ie": []}
    mx = {"in": 0, "il": 0, "ie": 0}
    cnt = {"in": 0, "il": 0, "ie": 0}
    if mode in ("perm", "rev"):
        for ln in body():
            o = json.loads(ln)
            for k in ids:
                if k in o:
                    cnt[k] += 1
                    if mode == "perm": ids[k].append(o[k])
                    else: mx[k] = max(mx[k], o[k])
    maps = {}
    rng = random.Random(seed)
    for k in ids:
        keep0 = k in ("in", "il")
        if mode == "perm":
            dom = sorted(set(ids[k]))
            img = dom[:]; rng.shuffle(img)
            m = dict(zip(dom, img))
            if keep0:
                assert 0 not in dom, "id 0 printed"
                m[0] = 0
            maps[k] = (lambda m: lambda x: m.get(x, x))(m)
        elif mode == "gap":
            maps[k] = (lambda z: lambda x: x if (z and x == 0) else 3 * x + 7)(keep0)
        elif mode == "big":
            maps[k] = (lambda z: lambda x: x if (z and x == 0) else x + 2**40)(keep0)
        elif mode == "rev":
            maps[k] = (lambda z, M: (lambda x: 0 if x == 0 else M + 1 - x) if z else (lambda x: M - x))(keep0, mx[k])
        else:
            raise SystemExit("bad mode")
    N, L, E = maps["in"], maps["il"], maps["ie"]

    def walk(o):
        if isinstance(o, list):
            return [walk(v) for v in o]
        if not isinstance(o, dict):
            return o
        r = {}
        for k, v in o.items():
            if k in SKIP: r[k] = v
            elif k in ("in",): r[k] = N(v)
            elif k in ("il",): r[k] = L(v)
            elif k in ("ie",): r[k] = E(v)
            elif k in N_KEYS and isinstance(v, int): r[k] = N(v)
            elif k in NL_KEYS: r[k] = [N(x) for x in v]
            elif k == "ctors" and v and all(isinstance(x, int) for x in v): r[k] = [N(x) for x in v]
            elif k in E_KEYS and isinstance(v, int): r[k] = E(v)
            elif k in L_KEYS and isinstance(v, int): r[k] = L(v)
            elif k in LL_KEYS: r[k] = [L(x) for x in v]
            else: r[k] = walk(v)
        return r

    with open(src, encoding="utf-8") as fi, open(dst, "w", encoding="utf-8", newline="\n") as f:
        f.write(next(fi).rstrip("\n") + "\n")
        for ln in fi:
            f.write(json.dumps(walk(json.loads(ln)), separators=(",", ":"), ensure_ascii=False) + "\n")
    print(f"{mode} seed={seed} names={cnt['in'] or '-'} levels={cnt['il'] or '-'} exprs={cnt['ie'] or '-'} max={mx}")

main()
