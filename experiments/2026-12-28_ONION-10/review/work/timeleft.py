"""Почему негодны ответы команд с файлами: первое место, где два прогона отдельной программы разошлись (judge_own.json), и проходит ли оно через нынешние MASKS судьи."""
import json,os,re,sys
from pathlib import Path
RUN="/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check10/snap/experiments/2026-12-28_ONION-10/run"
sys.path.insert(0,RUN)
for k in ("WORK","OUT","CACHE"): os.environ[k]="/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check10/work/ex/w"
import judge as J
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
O="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
TIME=re.compile(r'(?:\w*[Mm]s|render_fps|seconds|\w*Seconds)\\*":\s*[\d.]+$|in [\d.]+$'); n=0
for c in O:
    final=set(R(f"judge1_{c}","judge_обычная")["вопросы"]["негодные"]); own=R(f"ask_{c}","judge_own")["вопросы"]["негодные"]
    for q in sorted(final):
        if not re.search(r": команда \d+$",q): continue
        v=own.get(q); 
        if not v: print(c,q,"— в первом прогоне был годен"); continue
        x,y=v; i=next((k for k in range(min(len(x),len(y))) if x[k]!=y[k]),0); head=re.match(r"[\d.]*",x[i:])[0]; t=x[:i]+head; hit=bool(TIME.search(t)); n+=hit; print(c,q,"ВРЕМЯ" if hit else "иное",repr(t[-30:]),"маска стирает:",J.plain(x)!=x)
print("из-за времени",n)
