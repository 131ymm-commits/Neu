"""Слитая химера против слитых же отдельных файлов: в отчёте слита только химера."""
import json
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
z=R("chimera","many")["размер"]; P=sum(R(f"one_{c.removesuffix('-cli')}","one")["размер"]["без неё"] for c in z["обычная"] if c!="chimera")
for k in z:
    X=z[k]["chimera"]["без неё"]; O=sum(v["без неё"] for c,v in z[k].items() if c!="chimera"); print(k,"Х",X,"сумма О",O,"Х/О",round(X/O,4),"Х/Р",round(X/P,4),"Х/(Р, похудевшие как О)",round(X/(P*O/sum(v["без неё"] for c,v in z["обычная"].items() if c!="chimera")),4))
