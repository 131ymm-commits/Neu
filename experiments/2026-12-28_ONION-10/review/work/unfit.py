"""Сколько вопросов оказалось негодными и сколько среди них команд с файлами."""
import json
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text()); A=Path("/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check10/snap/experiments/2026-12-28_ONION-10/run/ask")
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
T=[0]*6
for c in ORDER:
    q=R(f"judge1_{c}","judge_обычная")["вопросы"]; bad=q["негодные"]; plan=json.loads((A/f"{c}.json").read_text())["файлы"]; names=[f["имя"] for f in plan]; cmds=sum(len(f["команды"]) for f in plan)
    bc=[x for x in bad if any(x.startswith(n+": команда ") for n in names)]; bf=[x for x in bad if any(x.startswith(n+": папка/") or x.startswith(n+": дом/") for n in names)]
    row=[q["вопросов"],q["годных"],len(bad),cmds,len(bc),len(bf)]; T=[a+b for a,b in zip(T,row)]; print(c,"вопросов",row[0],"годных",row[1],"негодных",row[2],"| команд с файлами",cmds,"из них негодны",len(bc),"| файлов негодно",len(bf),[x.split(": ",1)[1][:28] for x in bc+bf][:12])
print("ВСЕГО",T)
