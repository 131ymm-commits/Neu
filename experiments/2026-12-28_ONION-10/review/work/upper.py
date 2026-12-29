"""359 МБ «функций, которых у других нет»: что в них заведомо не «своё»."""
import json,re
from collections import defaultdict
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); C=json.loads((B/"onion10_single"/"copies.json").read_text())
by=C["точный кусок"]["по пакетам → [байт, из них нужно одной программе]"]; own=C["внутри химеры"]["по пакетам → [байт, у кого]"]
fn=C["исходная функция"]["скольким нужно → [штук, байт]"]["1"][1]; pk=C["пакет"]["скольким нужно → [штук, байт]"]["1"][1]; whole=sum(b for _,b in by.values())
print("нужно одной",whole,"функции только у одной",fn,"пакеты только у одной",pk,"общие пакеты, только она",fn-pk,"свой отпечаток",whole-fn,"запас до половины",fn-whole/2)
core=[k for k in by if k.startswith("core[")][0]; g=C["внутри химеры"]["уборка за типами, байт"]
print("уборка за типами",g,"core всего/одной",by[core],"в химере core",own[core][0],"уборки нужно ровно одной не меньше",g-(by[core][0]-by[core][1])-(own[core][0]-by[core][0]))
print("без имени пакета: всего, одной",by["без имени пакета"])
g2=defaultdict(list)
for k,(w,who) in own.items(): g2[k.split("[")[0]].append((k,w,who))
old=[(k,w) for n,v in g2.items() if n.startswith("vectorcraft") for k,w,who in v if who==["stencilcraft"]]; print("старая копия vectorcraft у stencilcraft: пакетов",len(old),"байт",sum(w for _,w in old),"есть ли пара у vectorcraft:",sum(any(who==["vectorcraft"] for _,_,who in g2[k.split("[")[0]]) for k,_ in old))
sec=[(k,w,who) for n,v in g2.items() if len(v)>1 for k,w,who in v if isinstance(who,list) and len(who)==1 and who[0].replace("-","_") not in n and not n.startswith("vectorcraft")]; print("вторые версии чужих пакетов, нужные одной:",len(sec),sum(w for _,w,_ in sec),[(k.split("[")[0],round(w/1e6,2),who[0]) for k,w,who in sorted(sec,key=lambda x:-x[1])[:9]])
