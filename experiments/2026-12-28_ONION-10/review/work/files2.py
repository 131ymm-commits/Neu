import json,re
from pathlib import Path
from collections import Counter
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
SN=Path("/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check10/snap/experiments/2026-12-28_ONION-10/run/ask")
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
tot=Counter()
for c in ORDER:
    said=R(f"ask_{c}","said"); plan=json.loads((SN/f"{c}.json").read_text()); J=R(f"judge1_{c}","judge_обычная")["вопросы"]; bad=set(J["негодные"]); allbad=J["вопросов"]-J["годных"]
    P={it["имя"]:(p,it.get("вход",{})) for p in("разговоры","файлы") for it in plan.get(p,[])}
    k=Counter(); ex=[]
    for q,a in said.items():
        t,w=q.split(": ",1)
        if not w.startswith(("папка/","дом/")): continue
        part,inp=P[t]; name=w.split("/",1)[1]
        kind="вход судьи" if w.startswith("папка/") and name in inp else "из разговора" if part=="разговоры" else "создан командами"
        same_as_input = kind=="вход судьи" and (a==inp[name][:700])
        k[kind+(" (не тронут)" if same_as_input else "")]+=1
        if q in bad: k["негодных: "+kind]+=1
        if c in("boxcraft","craft-anything","stencilcraft"): ex.append((q,kind,q in bad,a[:60]))
    tot+=k; print(c,dict(k),"негодных всего",allbad,"в списке",len(bad))
    for e in ex: print("    ",e)
print(dict(tot))
s=R("ask_soundcraft","said"); print([q for q in s if q.split(": ",1)[1].startswith(("папка/","дом/"))][:14])
