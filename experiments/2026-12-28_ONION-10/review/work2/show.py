import json
N=json.load(open('/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check11/snap/numbers.json'))
def short(x,d=0):
    if isinstance(x,dict):
        if d>=4: return f'<dict {len(x)}>'
        items=list(x.items()); 
        out={k:short(v,d+1) for k,v in items[:22]}
        if len(items)>22: out['...']=f'+{len(items)-22}'
        return out
    if isinstance(x,list):
        if len(x)>8: return [short(v,d+1) for v in x[:8]]+[f'...+{len(x)-8}']
        return [short(v,d+1) for v in x]
    if isinstance(x,str) and len(x)>300: return x[:300]+'…'
    return x
for k,v in N.items():
    if k in('вопросы','запуск, мс','круги','карта','копии'): continue
    print('##',k); print(json.dumps(short(v),ensure_ascii=False,indent=None)[:3500]); print()
