import json,re
from pathlib import Path
from collections import Counter
B=Path("/home/user/Neu/gha_out"); R=lambda j,n:json.loads((B/f"onion10_{j}"/f"{n}.json").read_text())
ORDER="photocraft vectorcraft filmcraft wordcraft gridcraft soundcraft lightcraft designcraft deckcraft effectcraft cadcraft figcraft texturecraft materialcraft loopcraft stencilcraft boxcraft craft-anything".split()
n=Counter(); kinds=Counter(); soft=Counter(); ex=[]; uniq=Counter(); same=Counter()
for c in ORDER:
    said=R(f"ask_{c}","said"); al=[]
    for q,a in said.items():
        w=q.split(": ",1)[1]
        if " {" not in w or w.startswith(("папка/","дом/","команда ")): continue
        n["req"]+=1; al.append(a)
        if re.search(r'"isError": true|^\{"code": -\d+',a): n["ref"]+=1; 
        elif a in("молчит","закончилась"): n[a]+=1
        else:
            n["ok"]+=1
            if re.search(r'(?i)\\?"(ok|success|applied|changed|handled)\\?": ?false|\\?"error\\?":|not available|unavailable|requires|no document|nothing selected|nothing to|cannot|must be|unknown',a[:700]): soft[c]+=1; ex.append((c,q[:60],a[:200]))
    cn=Counter(al); same[c]=(len(al),len(cn),cn.most_common(3)[0][1],sum(v for k,v in cn.most_common(3)))
print(n, "soft",sum(soft.values()),soft)
for c,v in same.items(): print(c,"просьб",v[0],"разных ответов",v[1],"самый частый",v[2],"три самых частых",v[3])
import random; random.seed(1)
for e in random.sample(ex,14): print(e)
