import subprocess, sys, itertools, time
def norm(t):
    o=[]
    for line in t.rstrip("\n").split("\n"):
        f=line.split()
        if f and f[0]=="B": o.append(" ".join(f[:3]))
        elif f and f[0]=="S": o.append(" ".join(f[:3]+f[4:]))
        else: o.append(line)
    return o
def run(b, args):
    try:
        r = subprocess.run(["./"+b]+args, capture_output=True, text=True, timeout=5); return (r.returncode, norm(r.stdout))
    except subprocess.TimeoutExpired: return (-9, "TIMEOUT")
t0=time.time(); diff=[]; tot=0
for (n,m,p), s in itertools.product([(2,2,3),(2,3,3),(3,3,3)], range(41, 53)):
    args=[str(x) for x in (n,m,p,s,30000,0,1,0,0)]
    tot+=1
    if run("flip_o",args)!=run("flip_K18",args): diff.append(("flip",args))
for (n,m,p,t), s in itertools.product([(2,3,3,15),(3,3,3,23),(2,2,4,14)], range(41, 47)):
    args=[str(x) for x in (n,m,p,s,100000,4,t,0)]
    tot+=1
    if run("pool_o",args)!=run("pool_K18",args): diff.append(("pool",args))
print("различий", len(diff), "из", tot, diff[:3], round(time.time()-t0,1), "с")
