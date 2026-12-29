import json,statistics
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
m=R("chimera","many"); print(m["размер"].keys()); size=m["размер"]
one={c:R(f"one_{c}","one") for c in ORDER}
P={c:one[c]["размер"]["без неё"] for c in ORDER}
O={c:size["обычная"][c+"-cli"]["без неё"] for c in ORDER}
X=size["обычная"]["chimera"]["без неё"]
print("X",X,"sumP",sum(P.values()),"share",X/sum(P.values()),"sumO",sum(O.values()),"X/O",X/sum(O.values()),"O/P",sum(O.values())/sum(P.values()),"low",max(P.values())/sum(P.values()))
for k in size: print(k,"chimera",size[k]["chimera"]["без неё"],"/P",size[k]["chimera"]["без неё"]/sum(P.values()),"sumO kind",sum(size[k][c+"-cli"]["без неё"] for c in ORDER),"/own O",size[k]["chimera"]["без неё"]/sum(size[k][c+"-cli"]["без неё"] for c in ORDER))
print("with names", size["обычная"]["chimera"]["с таблицей имён"], sum(one[c]["размер"]["с таблицей имён"] for c in ORDER))
for c in ORDER: print(c,P[c],O[c],round(O[c]/P[c],3))
print({k:R(k,"many")["размер"]["обычная"]["chimera"]["без неё"] for k in ("chimera","chimera_b","copies")})
print("сборка",m["сборка"],m.get("пересборка"))
s={c:R(f"small1_{c}","small") for c in ORDER}
print("xz P",sum(s[c]["xz -9, байт"]["Р"] for c in ORDER),"xz O",sum(s[c]["xz -9, байт"]["О"] for c in ORDER)); a=R("chimera","measure")["архив, байт"]; print(a)
print("P/X xz",sum(s[c]["xz -9, байт"]["Р"] for c in ORDER)/a["химера, xz -9"],"O solid/X",a["раздельные, xz -9"]/a["химера, xz -9"],"zstd",a["раздельные, zstd с памятью 2 ГБ"]/a["химера, zstd с памятью 2 ГБ"])
print("check bytes",all(s[c]["байт"]["Р"]==P[c] and s[c]["байт"]["О"]==O[c] and s[c]["байт"]["Х"]==X for c in ORDER))
for w in "РОХ":
    v=[s[c]["запуск, мс"][w]["медиана"] for c in ORDER]; print(w,min(v),max(v),statistics.median(v))
print({c:(s[c]["запуск, мс"]["Р"]["медиана"],s[c]["запуск, мс"]["О"]["медиана"],s[c]["запуск, мс"]["Х"]["медиана"]) for c in ORDER})
