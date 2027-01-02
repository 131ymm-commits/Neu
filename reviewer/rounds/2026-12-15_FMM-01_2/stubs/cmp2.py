import subprocess, sys, itertools
def norm(t):
    o=[]
    for line in t.rstrip("\n").split("\n"):
        f=line.split()
        if f and f[0]=="B": o.append(" ".join(f[:3]))
        elif f and f[0]=="S": o.append(" ".join(f[:3]+f[4:]))
        else: o.append(line)
    return o
def run(b, args):
    try: return subprocess.run(["./"+b]+args, capture_output=True, text=True, timeout=3).stdout
    except subprocess.TimeoutExpired: return "TIMEOUT"
a, b = sys.argv[1], sys.argv[2]
diff = 0; tot = 0; first = None; to = 0
for (n,m,p), L, s in itertools.product([(2,2,2),(2,2,3),(2,3,3)], [2,5,10], range(31, 51)):
    args = [str(x) for x in (n,m,p,s,20000,L,0,0,0)]
    oa, ob = run(a, args), run(b, args)
    tot += 1; to += (oa == "TIMEOUT")
    if norm(oa) != norm(ob):
        diff += 1
        if first is None: first = args
print(a, b, "различий", diff, "из", tot, "таймаутов", to, "первый", first)
