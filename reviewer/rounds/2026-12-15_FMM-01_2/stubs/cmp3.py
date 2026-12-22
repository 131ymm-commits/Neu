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
    try:
        r = subprocess.run(["./"+b]+args, capture_output=True, text=True, timeout=3); return (r.returncode, r.stdout)
    except subprocess.TimeoutExpired: return (-9, "TIMEOUT")
a, b = sys.argv[1], sys.argv[2]
diff = 0; tot = 0; first = None; rcs = {}
for (fmt, init, tgt), s in itertools.product([((2,2,2),"hi222_31.txt",7),((2,2,2),"hi222_32.txt",7),((2,2,2),"hi222_33.txt",7),((2,2,3),"hi223_31.txt",11),((2,2,3),"hi223_32.txt",11)], range(31, 41)):
    args = [str(x) for x in (*fmt, s, 2000, 4, tgt, 0, init)]
    (ra, oa), (rb, ob) = run(a, args), run(b, args)
    tot += 1; rcs[(ra, rb)] = rcs.get((ra, rb), 0) + 1
    if (ra, norm(oa)) != (rb, norm(ob)):
        diff += 1
        if first is None: first = args
print(a, b, "различий", diff, "из", tot, "коды", rcs, "первый", first)
