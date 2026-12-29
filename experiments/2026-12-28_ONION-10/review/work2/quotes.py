import re
from pathlib import Path
S=Path('/tmp/claude-0/-home-user-Neu/03008641-4ca3-5bdb-9d1c-c6bfbcad7f78/scratchpad/check11/snap'); E=Path('/home/user/Neu/experiments/2026-12-28_ONION-10')
T={f.name:re.sub(r'[*]','',f.read_text()) for f in S.glob('*.md')}|{n:re.sub(r'[*]','',(E/n).read_text()) for n in ('PLAN.md','DEVIATIONS.md')}
norm=lambda s: re.sub(r'\s+',' ',re.sub(r'[*]','',s).replace('„','«').replace('“','»')).strip()
r=(S.parent/'report.md').read_text()
for line in r.splitlines():
    for q in re.findall(r'«((?:[^«»]|«[^«»]*»)*)»',line.replace('**','')):
        for part in re.split(r'…',q):
            p=norm(part).strip(' .')
            if len(p)<14: continue
            hit=[n for n,t in T.items() if p in norm(t)]
            if not hit: print('НЕ ЦИТАТА:',p[:130])
