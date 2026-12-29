import json,re
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
c=R("single","copies"); by=c["точный кусок"]["по пакетам → [байт, из них нужно одной программе]"]
base=lambda k:k.split("[")[0]
L=("std", "core", "alloc", "hashbrown", "compiler_builtins", "gimli", "addr2line", "miniz_oxide", "rustc_demangle", "panic_unwind", "object", "memchr","std_detect")
tot=0;one=0
for k,v in by.items():
    if base(k) in L: print(k,[round(x/1e6,2) for x in v]); tot+=v[0]; one+=v[1]
print("sum",tot/1e6,one/1e6)
T=("core","alloc","std","std_detect","compiler_builtins"); a=[sum(v[i] for k,v in by.items() if base(k) in T) for i in (0,1)]; print("lang5",a,a[1]/a[0])
print("total",sum(v[0] for v in by.values()),sum(v[1] for v in by.values()))
for k,v in sorted(by.items(),key=lambda x:-x[1][0])[:40]: print("  ",k,[round(x/1e6,1) for x in v])
