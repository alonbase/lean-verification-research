import sys
n = int(sys.argv[1]); mode = sys.argv[2]; out = sys.argv[3]
META = '{"meta":{"exporter":{"name":"handcrafted","version":"0.1.0"},"format":{"version":"3.1.0"},"lean":{"githash":"0","version":"0"}}}'
with open(out, "w") as f:
    f.write(META + "\n" + '{"in":1,"str":{"pre":0,"str":"foo"}}\n')
    if mode == "hold": f.write('{"ie":1099511627776,"sort":0}\n')
    order = range(n) if mode in ("dense", "hold") else range(n - 1, -1, -1)
    for i in order: f.write('{"ie":%d,"sort":0}\n' % i)
    f.write('{"axiom":{"isUnsafe":false,"levelParams":[],"name":1,"type":0}}\n')
