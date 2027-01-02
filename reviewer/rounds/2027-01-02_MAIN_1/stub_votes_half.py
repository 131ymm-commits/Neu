# Проверяющий: самый популярный план — доля голосов, «лучший» и «в верхней половине» (та же правда, что у строки «уверенность головы»)
import json, collections, numpy as np
for s in ('main','rep'):
    tr=json.load(open(f'experiments/2026-10-28_SCORE-01/truth/{s}.json'))['tasks']
    import os
    f=f'experiments/2026-10-07_SELECT-01/evals/{s}_eval.jsonl'
    V={}
    for l in open(f):
        r=json.loads(l)
        if r['error'] is None and r['task'] in tr: V.setdefault(r['arm'],{}).setdefault(r['task'],[]).append(r['choice'])
    for arm,by in V.items():
        full=max(len(v) for v in by.values()); by={t:v for t,v in by.items() if len(v)==full}
        sh=[];best=[];half=[];rank=[]
        for t,v in by.items():
            c=collections.Counter(x for x in v if x is not None and x>=0)
            if not c: continue
            m=max(c.values()); top=[j for j in c if c[j]==m]
            y=tr[t]['truth']; order=sorted(range(8),key=lambda i:-y[i])
            sh.append(m/len(v)); best.append(np.mean([j==order[0] for j in top])); half.append(np.mean([order.index(j)<4 for j in top])); rank.append(np.mean([order.index(j)+1 for j in top]))
        n=len(sh); se=np.std(half)/n**.5
        print(s,arm,'задач',n,'голосов',full,'доля голосов %.3f'%np.mean(sh),'лучший %.3f'%np.mean(best),'в верхней половине %.3f ± %.3f'%(np.mean(half),1.96*se),'среднее место %.2f'%np.mean(rank))
