import json,re
from collections import Counter
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
for d in sorted(B.glob("onion10_cause_*")):
    j=d.name.removeprefix("onion10_"); c=j.split("_")[1]; k=R(j,"cause"); a=R(j,"again"); f=R(f"again1_{c}","again")
    print("=====",j,{x:(v if len(str(v))<700 else str(v)[:700]) for x,v in k.items() if x not in("сборка",)})
    for q,t in a["вопросы"].items():
        P=[x for n,x in t["Р"]]; Z=[x for n,x in t["причина"]]; fP=[x for n,x in f["вопросы"].get(q,{}).get("Р",[])]; fX=[x for n,x in f["вопросы"].get(q,{}).get("обычная",[])]
        print("  Q",q[:70],"ans P/prich",len(P),len(Z),"| prich==P",Z==P,"| prich==Х(1-й)",Z==fX,"| P==P(1-й)",P==fP, "| в первом спорный", fP!=fX)
    miss=[q for q in f["вопросы"] if f["вопросы"][q]["Р"]!=f["вопросы"][q]["обычная"] and q not in a["вопросы"]]; print("  не спрошены:",miss)
