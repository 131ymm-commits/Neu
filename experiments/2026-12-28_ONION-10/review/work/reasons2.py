"""Отказы 6260 по причинам, как их называет сама программа."""
import json,re
from collections import Counter,defaultdict
from pathlib import Path
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
RULES=[("окно",r"desktop UI command|needs the open .{0,30} window|needs the (?:app|desktop|window)|open window|only in the (?:app|window)|interactive|UI only|user interface"),
("запрет файлов/сети",r"confined|automation-read-root|automation-write|disabled for automation|not allowed|denied|permission|host paths"),
("нет нужного в просьбе",r"missing|required|must be|need [`'‹\"\\]|needs? (?:a|an|the)? ?[`'\"\\]|need a|no [`'\"\\]+\w+[`'\"\\]+ given|did not match any variant|failed to deserialize|expected|invalid (?:parameters|params|type)|bad param|bad command param|unknown field|not given|provide|specify|empty"),
("не то состояние: ничего не выбрано, нет такого в документе",r"not available|unavailable|nothing (?:is )?selected|select (?:a|an|text|one|two|some|at least)|no .{0,40}(?:selected|open|selection|clip|layer|document|sequence|drawing|active)|isn.t in|not in |first$| first|no such|not found|does not exist|doesn.t exist|there (?:is|are) no|nothing to|has no|have no|no \w+")]
tot=Counter(); by=defaultdict(Counter); rest=Counter()
for c in ORDER:
    for q,a in R(f"ask_{c}","said").items():
        if "{" not in q: continue
        if not (re.search(r'"isError": true',a) or re.search(r'"code": -\d+',a)): continue
        for n,r in RULES:
            if re.search(r,a[:1200],re.I): tot[n]+=1; by[c][n]+=1; break
        else: tot["прочее"]+=1; by[c]["прочее"]+=1; rest[a[:200]]+=1
print(sum(tot.values()),tot)
for c in ORDER: print(c,dict(by[c]))
for t,n in rest.most_common(14): print(n,t)
