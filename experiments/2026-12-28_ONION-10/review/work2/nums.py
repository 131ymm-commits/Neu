import json,re,statistics as S,itertools
from pathlib import Path
from collections import Counter
G=Path('/home/user/Neu/gha_out'); R=lambda j,n: json.loads((G/f'onion10_{j}'/f'{n}.json').read_text())
names=[f.name.split('onion10_one_')[1] for f in sorted(G.glob('onion10_one_*'))]
print('=== 1. копии: оба порядка, равные условия'); c=R('single','copies'); A=c['сумма по программам, байт']; B=c['точный кусок']['объединение, байт']; s=c['без копий под типы']; C=s['сумма по программам, байт']; D=s['объединение, байт']
m=lambda x: round(x/1e6,1)
print('порознь',m(A),'база',m(B),'копии порознь',m(C),'всё',m(D)); print('в одиночку: база',m(A-B),'копии',m(A-C),'| вторым шагом: копии',m(B-D),'база',m(C-D),'| среднее двух порядков: база',m(((A-B)+(C-D))/2),'копии',m(((A-C)+(B-D))/2))
size=R('chimera','many')['размер']; X=size['обычная']['chimera']['без неё']; P={n:R(f'one_{n}','one')['размер']['без неё'] for n in names}; sP=sum(P.values()); sO=sum(size['обычная'][f'{n}-cli']['без неё'] for n in names)
print('химера',m(X),'Р',m(sP),'О',m(sO),'Р−Х',m(sP-X),'О−Х',m(sO-X)); cut=B-D
print('химера без копий',m(X-cut),'к Р',round((X-cut)/sP,3),'к О',round((X-cut)/sO,3),'| если безымянное ужмётся в той же доле: к Р',round((X*D/B)/sP,3)); print('D/A',round(D/A,3))
i=c['внутри химеры']; print({k:v for k,v in i.items() if isinstance(v,int)})
M=R('chimera','measure'); u=M['карта']['скольким нужен → [кусков, байт]']; print('кусков в объединении',sum(v[0] for v in u.values()),'байт',sum(v[1] for v in u.values()))
print('слитая экономит у химеры',m(X-size['слитая']['chimera']['без неё']))
print('=== 2. запуск из measure.json, мс [О, Х], медиана двадцати');
for j in ('chimera','chimera_b','chimera2'):
    try: q=R(j,'measure')['запуск, мс [раздельная, химера]']
    except Exception as e: print(j,e); continue
    print(j,{k:[round(S.median(v[i] for v in t.values()),2) for i in (0,1)]+[min(v[1] for v in t.values()),max(v[1] for v in t.values())] for k,t in q.items()})
sm={n:R(f'small1_{n}','small')['запуск, мс'] for n in names}; print('small1 середины Р,О,Х',[round(S.median(v[k]['медиана'] for v in sm.values()),2) for k in 'РОХ'],'О размах',min(v['О']['медиана'] for v in sm.values()),max(v['О']['медиана'] for v in sm.values()))
print('=== 3. память: все замеры, МБ'); al={}
for j in ('chimera','chimera_b','chimera2'):
    mem=R(j,'measure')['память']
    for k in ('обычная','закреплённая'):
        r={w:[round(t['всего, КБ']*1024/1e6) for t in mem[f'{k}, {w}']] for w in ('раздельно','химера')}; al.setdefault(k,[]).append(r); print(j,k,r,'отношение середин',round(sorted(r['химера'])[1]/sorted(r['раздельно'])[1],3))
for k in al:
    a=[x for r in al[k] for x in r['раздельно']]; b=[x for r in al[k] for x in r['химера']]; print(k,'средние',round(S.mean(a)),round(S.mean(b)),'отношение',round(S.mean(b)/S.mean(a),3))
    # перестановка внутри каждой машины: 20^3 = 8000 разбиений, полный перебор
    d0=sum(S.mean(r['химера'])-S.mean(r['раздельно']) for r in al[k]); parts=[[ (S.mean([v[i] for i in cmb])-S.mean([v[i] for i in range(6) if i not in cmb])) for cmb in itertools.combinations(range(6),3)] for v in [r['химера']+r['раздельно'] for r in al[k]]]
    n=e=0
    for x in itertools.product(*parts): n+=1; e+= sum(x)<=d0+1e-9
    two=[r for r in al[k][:2]]; d2=sum(S.mean(r['химера'])-S.mean(r['раздельно']) for r in two); n2=e2=0
    for x in itertools.product(*parts[:2]): n2+=1; e2+= sum(x)<=d2+1e-9
    print('   p (химера меньше), три машины',round(e/n,4),'две машины',round(e2/n2,4))
