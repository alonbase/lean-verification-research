import json,sys,collections
R=collections.defaultdict(list)
for l in open(sys.argv[1]):
    d=json.loads(l); v,t,e,r,h=d['label'].split('|')
    R[(e,t,v)].append(d)
print("export tool variant n exits wall_s tree_peak_MB per-exe(max) maxrss user_s")
for e in ['Init','Std','Lean']:
  for t in ['parseonly','leanchecker','lakecheck','comparator']:
    for v in ['base','idt']:
      L=R.get((e,t,v),[])
      if not L: print(e,t,v,'MISSING'); continue
      ex={}
      for d in L:
        for k,x in d['peak_anon_mb_by_exe'].items(): ex[k]=max(ex.get(k,0),x)
      print(e,t,v,len(L),[d['exit'] for d in L],[round(d['wall_s'],1) for d in L],[d['tree_peak_anon_mb'] for d in L],ex,[d['max_child_maxrss_mb'] for d in L],[round(d['user_s'],1) for d in L],[d['label'].split('|')[4] for d in L])
