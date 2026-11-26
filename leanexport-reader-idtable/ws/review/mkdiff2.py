import random, os
random.seed(777)
HUGE=[2**64+1, 2**32, 2**64-1, 2**63, 2**70]
def assign(count, start, mode):
    # returns list of indices for objects in emission order
    if mode=="dense": return list(range(start,start+count))
    if mode=="perm":
        xs=list(range(start,start+count)); random.shuffle(xs); return xs
    if mode=="gappy":
        pool=list(range(start,start+count*2))+random.sample(HUGE,2)
        return random.sample(pool,count)
    if mode=="catchup":
        xs=list(range(start,start+count))
        if count>=3:
            i=random.randint(0,count-2); j=random.randint(i+1,count-1)
            xs[i],xs[j]=xs[j],xs[i]
        return xs
cases=[]
for _ in range(20000):
    nN=random.randint(0,6); nL=random.randint(0,4); nE=random.randint(1,8)
    modes=["dense","perm","gappy","catchup"]
    ni=[0]+assign(nN,1,random.choice(modes)); li=[0]+assign(nL,1,random.choice(modes)); ei=assign(nE,0,random.choice(modes))
    lines=[]
    # emit names: name k (k>=1) has pre = random earlier name
    for k in range(1,nN+1):
        pre=ni[random.randint(0,k-1)]
        if random.random()<0.85: lines.append("{\"in\":%d,\"str\":{\"pre\":%d,\"str\":\"s%d\"}}"%(ni[k],pre,random.randint(0,2)))
        else: lines.append("{\"in\":%d,\"num\":{\"pre\":%d,\"i\":%d}}"%(ni[k],pre,random.randint(0,3)))
    for k in range(1,nL+1):
        r=random.random()
        if r<0.5: lines.append("{\"il\":%d,\"succ\":%d}"%(li[k],li[random.randint(0,k-1)]))
        elif r<0.8: lines.append("{\"il\":%d,\"max\":[%d,%d]}"%(li[k],li[random.randint(0,k-1)],li[random.randint(0,k-1)]))
        else: lines.append("{\"il\":%d,\"param\":%d}"%(li[k],random.choice(ni)))
    for k in range(nE):
        r=random.random()
        if k==0 or r<0.3: lines.append("{\"ie\":%d,\"sort\":%d}"%(ei[k],random.choice(li)))
        elif r<0.5: lines.append("{\"ie\":%d,\"app\":{\"fn\":%d,\"arg\":%d}}"%(ei[k],ei[random.randint(0,k-1)],ei[random.randint(0,k-1)]))
        elif r<0.7: lines.append("{\"ie\":%d,\"forallE\":{\"name\":%d,\"type\":%d,\"body\":%d,\"binderInfo\":\"implicit\"}}"%(ei[k],random.choice(ni),ei[random.randint(0,k-1)],ei[random.randint(0,k-1)]))
        elif r<0.8: lines.append("{\"ie\":%d,\"bvar\":%d}"%(ei[k],random.randint(0,2)))
        elif r<0.9: lines.append("{\"ie\":%d,\"const\":{\"name\":%d,\"us\":[%d]}}"%(ei[k],random.choice(ni),random.choice(li)))
        else: lines.append("{\"ie\":%d,\"lam\":{\"name\":%d,\"type\":%d,\"body\":%d,\"binderInfo\":\"default\"}}"%(ei[k],random.choice(ni),ei[random.randint(0,k-1)],ei[random.randint(0,k-1)]))
    # interleave kinds (preserve per-kind order), keep relative order of deps approx
    for _ in range(random.randint(1,3)):
        if random.random()<0.6: lines.append("{\"axiom\":{\"name\":%d,\"levelParams\":[],\"type\":%d,\"isUnsafe\":false}}"%(random.choice(ni),random.choice(ei)))
        else: lines.append("{\"def\":{\"name\":%d,\"levelParams\":[%d],\"type\":%d,\"value\":%d,\"hints\":\"opaque\",\"safety\":\"safe\",\"all\":[%d]}}"%(random.choice(ni),random.choice(ni),random.choice(ei),random.choice(ei),random.choice(ni)))
    # mutations: duplicate line, drop a line, reference unbound
    r=random.random()
    if r<0.1 and lines: lines.insert(random.randint(0,len(lines)), random.choice(lines))
    elif r<0.2 and len(lines)>1: del lines[random.randint(0,len(lines)-2)]
    cases.append("\n".join(lines)+"\n")
open(os.path.expanduser("~/rhwork/review/cases2.txt"),"w").write("%%%\n".join(cases))
