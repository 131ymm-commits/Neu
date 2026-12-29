import json,re
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
T=Path("/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check10/snap/experiments/2026-12-28_ONION-10/REPORT.md").read_text()
from decimal import Decimal as D, ROUND_HALF_UP
f=lambda x,n:str(D(str(x)).quantize(D(1).scaleb(-n),ROUND_HALF_UP)).replace(".",",")
m=R("chimera","many")["размер"]["обычная"]; only=R("chimera","measure")["карта"]["только у неё, байт"]; bad=0
for line in T.splitlines():
    g=[x.strip() for x in line.strip("|").split("|")]
    if len(g)==7 and g[0] in only or len(g)==7 and g[0]+"-cli" in only:
        c=g[0]; one=R(f"one_{c}","one")["размер"]["без неё"]; s=R(f"small1_{c}","small")["запуск, мс"]; j=R(f"judge1_{c}","judge_обычная"); q=j["вопросы"]; p=j["проверки"]["сравнение"]
        want=[f(one/1e6,1),f(m[c+"-cli"]["без неё"]/1e6,1),f(only[c+"-cli"]/1e6,1),f'{f(s["Р"]["медиана"],1)} → {f(s["Х"]["медиана"],1)}',f'{q["годных"]+p["проверок, проходящих на своей"]:,}'.replace(","," "),str(q["разошлись"]+p["сломались"]+p["исчезли"])]
        if want!=g[1:]: bad+=1; print("ROW",c,g[1:],want)
print("rows with mismatch",bad)
