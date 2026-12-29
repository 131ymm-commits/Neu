import json,os,sys
from pathlib import Path
G=Path('/home/user/Neu/gha_out')
def short(x,d=0):
    if isinstance(x,dict):
        it=list(x.items()); o={k:short(v,d+1) for k,v in it[:9]}
        if len(it)>9:o['…']=f'+{len(it)-9}'
        return o
    if isinstance(x,list):
        return [short(v,d+1) for v in x[:4]]+([f'…+{len(x)-4}'] if len(x)>4 else [])
    if isinstance(x,str) and len(x)>140: return x[:140]+'…'
    return x
for p in ('onion10_judge1_soundcraft/judge_обычная.json','onion10_judge1_soundcraft/judge_О.json','onion10_judge2_wordcraft/judge_обычная.json','onion10_again1_soundcraft/again.json','onion10_again2_wordcraft/again.json'):
    f=G/p; print('##',p,f.exists(), os.listdir(f.parent)); 
    if f.exists(): print(json.dumps(short(json.loads(f.read_text())),ensure_ascii=False)[:2600]); print()
many=json.loads((G/'onion10_chimera/many.json').read_text()); print(many.keys()); print(json.dumps(short(many['химера']),ensure_ascii=False)[:1800]); print(json.dumps(many['химера']['спорные подмены'],ensure_ascii=False)[:2500])
