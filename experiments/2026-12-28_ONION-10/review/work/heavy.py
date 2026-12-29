"""Память без самой тяжёлой программы (materialcraft) и своя изменённая память файла программы."""
import json
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); mid=lambda v:sorted(v)[1]
for j in ("chimera","chimera_b"):
    M=json.loads((B/f"onion10_{j}"/"measure.json").read_text())["память"]
    for kind in ("обычная","закреплённая"):
        a,b=M[f"{kind}, раздельно"],M[f"{kind}, химера"]; f=lambda t:(t["всего, КБ"]-t["по программам"]["materialcraft-cli"])/1024; d=lambda t:round(t["виды"]["программа: Private_Dirty"]/1024,1)
        print(j,kind,"без materialcraft",round(mid([f(t) for t in a])),"→",round(mid([f(t) for t in b])),"доля",round(mid([f(t) for t in b])/mid([f(t) for t in a]),2),"| сам materialcraft",[round(t["по программам"]["materialcraft-cli"]/1024) for t in (*a,*b)],"| изменённая память файла",[d(t) for t in a],[d(t) for t in b])
