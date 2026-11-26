# Random small export files with out-of-order / duplicate / dangling ids, for ck sparse diff.
import json, random, sys, os
out = sys.argv[1]; N = int(sys.argv[2])
META = '{"meta":{"exporter":{"name":"handcrafted","version":"0.1.0"},"format":{"version":"3.1.0"},"lean":{"githash":"0","version":"0"}}}'
def ids(rng, k, start):
    pool = list(range(start, start + k))
    mode = rng.choice(["perm", "rev", "blocks", "mixed"])
    if mode == "perm": rng.shuffle(pool)
    elif mode == "rev": pool.reverse()
    elif mode == "blocks":
        b = []; i = 0
        while i < len(pool):
            w = rng.randint(1, 4); seg = pool[i:i+w]; seg.reverse(); b += seg; i += w
        pool = b
    else:
        pool = sorted(pool, key=lambda x: x + rng.randint(-3, 3))
    # occasional duplicate, occasional big id, occasional skip
    if pool and rng.random() < 0.06: pool.insert(rng.randint(0, len(pool)), rng.choice(pool))
    if rng.random() < 0.1: pool.insert(rng.randint(0, len(pool)), 2**64 + rng.randint(0, 3))
    if rng.random() < 0.04 and len(pool) > 2: pool.pop(rng.randint(0, len(pool)-1))
    if rng.random() < 0.03: pool.insert(rng.randint(0, len(pool)), 0)
    return pool
for t in range(N):
    rng = random.Random(t + 100000)
    L = [META]
    nn = ids(rng, rng.randint(1, 12), 1); defn = set([0])
    for i in nn:
        pre = rng.choice(sorted(defn)) if rng.random() < 0.985 else rng.randint(0, 9)
        L.append(json.dumps({"in": i, "str": {"pre": pre, "str": "n%d" % i}}, separators=(",", ":")))
        defn.add(i)
    lv = ids(rng, rng.randint(0, 5), 1); dl = set([0])
    for i in lv:
        p = rng.choice(sorted(dl)) if rng.random() < 0.985 else rng.randint(0, 9)
        L.append(json.dumps({"il": i, "succ": p}, separators=(",", ":"))); dl.add(i)
    ex = ids(rng, rng.randint(1, 25), 0); de = []
    for i in ex:
        if de and rng.random() < 0.5:
            f = rng.choice(de) if rng.random() < 0.985 else rng.randint(0, 12)
            a = rng.choice(de) if rng.random() < 0.985 else rng.randint(0, 12)
            L.append(json.dumps({"ie": i, "app": {"fn": f, "arg": a}}, separators=(",", ":")))
        else:
            s = rng.choice(sorted(dl)) if rng.random() < 0.985 else rng.randint(0, 9)
            L.append(json.dumps({"ie": i, "sort": s}, separators=(",", ":")))
        de.append(i)
    names = sorted(defn - {0}) or [0]
    for k in range(rng.randint(1, 3)):
        n = rng.choice(names) if rng.random() < 0.985 else rng.randint(0, 12)
        ty = rng.choice(de) if rng.random() < 0.985 else rng.randint(0, 12)
        L.append(json.dumps({"axiom": {"isUnsafe": False, "levelParams": [], "name": n, "type": ty}}, separators=(",", ":")))
    # occasionally move a definition line after its use
    if rng.random() < 0.03 and len(L) > 3:
        j = rng.randint(1, len(L) - 2); L.append(L.pop(j))
    open(os.path.join(out, "f%03d.ndjson" % t), "w").write("\n".join(L) + "\n")
