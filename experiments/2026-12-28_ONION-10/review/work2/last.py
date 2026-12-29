import json,re
from pathlib import Path
from collections import Counter,defaultdict
G=Path('/home/user/Neu/gha_out'); R=lambda j,n: json.loads((G/f'onion10_{j}'/f'{n}.json').read_text())
names=[f.name.split('onion10_one_')[1] for f in sorted(G.glob('onion10_one_*'))]
clean=lambda t:{k:v for k,v in t.items() if k.strip()}
own={c:clean(R(f'one_{c}','pieces')) for c in names}
print('=== 1. спорные подмены: кто собран с этими пакетами и что в химере')
for job in ('chimera','chimera2'):
    com=clean(R(job,'pieces'))
    for n in ('egui-wgpu','wgpu-hal','egui-phosphor'):
        print(job,n,'в химере:',[k for k in com if k.rsplit(' ',1)[0]==n],'| у программ:',{k:[c for c in names if k in own[c]] for k in sorted({k for c in names for k in own[c] if k.rsplit(' ',1)[0]==n})})
lock=(G/'onion10_chimera/chimera.lock').read_text(); print('неиспользованные подмены:',[re.findall(r'name = "([^"]+)"\s+version = "([^"]+)"(?:\s+source = "([^"]+)")?',b)[:1] for b in lock.split('[[patch.unused]]')[1:]])
log=(G/'onion10_chimera/log.txt').read_text(); print('в журнале о подменах:',re.findall(r'[^\n]*(?:was not used|unused patch|Patch)[^\n]*',log)[:6])
print('=== 2. чужие версии и переключатели, свой счёт')
def room(v): a=[int(x) for x in re.findall(r'\d+',v)[:3]]+[0,0,0]; return (a[0],) if a[0] else (0,a[1]) if a[1] else (0,0,a[2])
known={k for t in own.values() for k in t}
for job in ('chimera','chimera2'):
    com=clean(R(job,'pieces')); have=defaultdict(dict)
    for k,s in com.items(): n,v=k.rsplit(' ',1); have[n,room(v)][k]=set(s)
    c=Counter()
    for t in own.values():
        for k,s in t.items():
            n,v=k.rsplit(' ',1); now=have.get((n,room(v)))
            if not now: c['нет линии']+=1; continue
            c['пар']+=1; ch=k not in now; c['чужая версия']+=ch; c['ничья версия']+=ch and not (set(now)&known); got=now[k] if not ch else set.union(*now.values()); more=bool(got-set(s)) ; c['лишние']+=more; c['лишние при той же']+=more and not ch
    print(job,dict(c),'видов',len(com))
print('=== 3. свои копии (второй круг): сколько адресов переписано у программ')
for j in ('own_link','own_check','chimera3'):
    d=G/f'onion10_{j}'
    if not d.exists(): print(j,'нет'); continue
    for f in d.glob('*.json'):
        t=f.read_text()
        if 'адресов переписано' in t:
            x=json.loads(t)
            def find(o,p=''):
                if isinstance(o,dict):
                    if 'адресов переписано у программы' in o: print(j,f.name,p,{k:v for k,v in o.items() if not isinstance(v,list)})
                    else: [find(v,f'{p}/{k}') for k,v in o.items()]
            find(x)
