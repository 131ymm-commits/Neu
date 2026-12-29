import json,re
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
SN=Path("/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check10/snap/experiments/2026-12-28_ONION-10/run/ask")
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
T=dict(req=0,ref=0,cmd=0,files=0,other=0,inp=0,home=0,talkfiles=0,trunc=0); rows=[]
for c in ORDER:
    said=R(f"ask_{c}","said"); plan=json.loads((SN/f"{c}.json").read_text())
    inputs={}
    for part in ("разговоры","файлы"):
        for it in plan.get(part,[]): inputs[it["имя"]]=(part,set(it.get("вход",{})))
    r=dict(req=0,ref=0,cmd=0,files=0,other=0,inp=0,home=0,talkfiles=0,trunc=0,cmdfiles=0)
    for q,a in said.items():
        t,w=q.split(": ",1)
        if w.startswith(("папка/","дом/")):
            r["files"]+=1; part,inp=inputs[t]
            if w.startswith("дом/"): r["home"]+=1
            elif w[6:] in inp: r["inp"]+=1
            if part=="разговоры": r["talkfiles"]+=1
            elif w.startswith("папка/") and w[6:] not in inp: r["cmdfiles"]+=1
        elif w.startswith("команда ") and w[8:].isdigit(): r["cmd"]+=1
        elif " {" in w: r["req"]+=1; r["ref"]+=bool(re.search(r'"isError": true|^\{"code": -\d+',a)); r["trunc"]+=len(a)>=700 and not re.search(r'"isError": (true|false)',a)
        else: r["other"]+=1
    rows.append((c,r)); 
    for k in r: T[k]=T.get(k,0)+r[k]
for c,r in rows: print(c,r, "отказов %",round(100*r["ref"]/max(1,r["req"])), "команд в плане",sum(len(i["команды"]) for i in json.loads((SN/f"{c}.json").read_text()).get("файлы",[])))
print(T,T["ref"]/T["req"])
