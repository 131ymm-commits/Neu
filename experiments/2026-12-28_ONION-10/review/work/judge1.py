import json
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
tg=ts=0; own_total=0
for c in ORDER:
    x,o=R(f"judge1_{c}","judge_обычная"),R(f"judge1_{c}","judge_О")
    q=x["вопросы"]; oq=o["вопросы"]; ch=x.get("проверки",{}); cmpx=ch.get("сравнение",{}); cmpo=o.get("проверки",{}).get("сравнение",{})
    good=q["годных"]+cmpx.get("проверок, проходящих на своей",0); bad=q["разошлись"]+cmpx.get("сломались",0)+cmpx.get("исчезли",0); tg+=good; ts+=bad; own_total+=cmpx.get("проверок, проходящих на своей",0)
    print(c,"вопр",q["вопросов"],"годн",q["годных"],"разош",q["разошлись"],"тудасюда",q["то так, то эдак"],"смысл",len(q["разошлись по смыслу"]),"порядок",q["разошлись только порядком ключей"],"сжат",q["разошлись только сжатием"],"| О:",oq["разошлись"],oq["то так, то эдак"],"| проверки", {k:v for k,v in ch.items() if k!="сравнение"}, {k:v for k,v in cmpx.items()}, "| О", {k:v for k,v in cmpo.items() if k in("сломались","исчезли","какие сломались","какие исчезли","то так, то эдак")},"| негодных",q["вопросов"]-q["годных"], q["негодные"][:6])
print("total good",tg,"diverged",ts,"own checks",own_total)
