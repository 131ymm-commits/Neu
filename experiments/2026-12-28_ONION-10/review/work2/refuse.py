# отказы: что на самом деле сказано в ответах, своими группами
import json,re
from pathlib import Path
from collections import Counter,defaultdict
G=Path('/home/user/Neu/gha_out'); R=lambda j,n: json.loads((G/f'onion10_{j}'/f'{n}.json').read_text())
names=[f.name.split('onion10_one_')[1] for f in sorted(G.glob('onion10_one_*'))]
REF=re.compile(r'"isError": true|^\{"code": -\d+')
WHY=(("окно",r"desktop UI command|needs the open \w+ window|needs the running app"),("недоступна",r"not available|no \w+(?: \w+)? (?:is )?(?:open|selected)|no active \w+|nothing (?:is )?selected"),("подробности",r"missing|required|must be|invalid param|bad param|did not match any variant|deserialize param|\bneeds? (?:a |an )?\\*`|\b(?:give|pass) (?:a |an )?\\*`"))
g=defaultdict(Counter); prog=defaultdict(Counter); n=Counter(); ex={}
def norm(a):
    m=re.search(r'"text": "(.*)',a,re.S); s=(m[1] if m else a); s=re.sub(r'\\+["n`]',"'",s); s=re.sub(r"'[^']{1,60}'","'…'",s); s=re.sub(r'\b[a-z]\w*(?:\.\w+)+\b','КОМАНДА',s); s=re.sub(r'\d+(?:\.\d+)?','N',s); return re.sub(r'\s+',' ',s)[:120]
for c in names:
    for q,a in R(f'ask_{c}','said').items():
        w=q.split(': ',1)[1]
        if w.startswith(('папка/','дом/')) or ' {' not in w: continue
        n['просьб']+=1
        if not REF.search(a): continue
        n['отказ']+=1; k=next((k for k,p in WHY if re.search(p,a)),'иное'); n[k]+=1; g[k][norm(a)]+=1; prog[k][c]+=1; ex.setdefault((k,norm(a)),(c,q[:70],a[:330]))
print(dict(n))
for k in ('недоступна','подробности','окно','иное'):
    print('=====',k,n[k],'по программам',dict(prog[k].most_common(8)))
    for s,x in g[k].most_common(16 if k=='недоступна' else 9): print('  ',x,'|',s)
