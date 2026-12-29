import json,re,itertools,statistics as S
from pathlib import Path
from collections import Counter
G=Path('/home/user/Neu/gha_out'); X=Path('/home/user/Neu/experiments/2026-12-28_ONION-10'); R=lambda j,n: json.loads((G/f'onion10_{j}'/f'{n}.json').read_text())
names=[f.name.split('onion10_one_')[1] for f in sorted(G.glob('onion10_one_*'))]
tot=Counter(); per={}
for c in names:
    plan=json.loads((X/'run/ask'/f'{c}.json').read_text()); kind={}; put={}
    for part in ('разговоры','файлы'):
        for it in plan.get(part,[]): kind[it['имя']]=part; put[it['имя']]=set(it.get('вход',{}))
    bad=set(R(f'judge1_{c}','judge_обычная')['вопросы']['негодные']); k=Counter()
    for q in R(f'ask_{c}','said'):
        t,w=q.split(': ',1); m=re.match(r'(папка|дом)/(.+)',w,re.S)
        if m:
            who='судья' if m[1]=='папка' and m[2] in put[t] else 'команды' if kind[t]=='файлы' else 'разговор'; k[who]+=1
            if who=='команды': k['годных']+=q not in bad
        elif re.fullmatch(r'команда \d+',w): k['команд']+=1; k['команд негодных']+=q in bad
    per[c]=dict(k); tot+=k
print('файлы',dict(tot)); print({c:(v.get('команды',0),v.get('годных',0)) for c,v in per.items()})
f=o=0
for c in names:
    j=R(f'judge1_{c}','judge_обычная'); f+=j['вопросы']['годных']; o+=j['проверки'].get('сравнение',{}).get('проверок, проходящих на своей',0)
print('годных вопросов',f,'проверок',o,'вместе',f+o)
t={c:R(f'one_{c}','one')['дерево'][c] for c in names}; n=lambda v: len(v) if isinstance(v,(list,dict)) else (v or 0)
print('поднято версий',sum(n(v.get('поднято версий')) for v in t.values()),'у',sum(n(v.get('поднято версий'))>0 for v in t.values()),'подмен',sum(n(v.get('подмен добавлено')) for v in t.values()),'с правками',sum(bool(v.get('правка')) for v in t.values()))
for k in ('обычная','закреплённая'):
    J=[[ [r['всего, КБ'] for r in R(j,'measure')['память'][f'{k}, {w}']] for w in ('раздельно','химера')] for j in ('chimera','chimera_b','chimera2')]
    d=sum(S.mean(b)-S.mean(a) for a,b in J); P=[[S.mean([v[i] for i in c])-S.mean([v[i] for i in range(6) if i not in c]) for c in itertools.combinations(range(6),3)] for v in (b+a for a,b in J)]
    al=[sum(x) for x in itertools.product(*P)]; print(k,'отношение средних',round(sum(S.mean(b) for a,b in J)/sum(S.mean(a) for a,b in J),3),'p одностороннее',round(sum(x<=d+1e-6 for x in al)/len(al),4),'двустороннее',round(sum(abs(x)>=abs(d)-1e-6 for x in al)/len(al),4))
