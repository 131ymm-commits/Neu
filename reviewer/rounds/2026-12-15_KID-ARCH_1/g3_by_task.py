"""KID-ARCH р1, пост-хок: G3 SOCIAL-3 (grow100 − scratch) по задачам, парный t по сидам 0–11 (t 0,975 при 11 ст. св. = 2,200985).
Чтение файлов сидов gha_out/kpart_s<сид>[r]/ — после итогов и отчёта SOCIAL-3; mean8 сверяется с partner_sum.json (G3)."""
import json, glob, os, math, collections
ROOT='/home/user/Neu/gha_out'
files=collections.defaultdict(list)
import re
for f in [g for g in glob.glob(os.path.join(ROOT,'kpart_s*','*_s*.json')) if re.search(r'/kpart_s\d+r?/', g)]:
    d=json.load(open(f))
    files[(d['arm'], d['seed'])].append(f)
dups={k:v for k,v in files.items() if len(v)>1}
print('dups', dups)
def final(arm, seed):
    f=files[(arm,seed)][0]; d=json.load(open(f))
    pts=[p for p in d['curve'] if p['step']==300000]
    assert len(pts)==1
    return d, pts[0]
T95={11:2.200985}
tasks=None
for arm_a, arm_b in [('grow100','scratch'),('growr100','scratch'),('grow100','growr100')]:
    diffs=[]; spd=[]
    for s in range(12):
        da,pa=final(arm_a,s); db,pb=final(arm_b,s)
        if tasks is None: tasks=da['new']
        diffs.append([x-y for x,y in zip(pa['new_in'],pb['new_in'])])
    n=len(diffs)
    print(arm_a,'-',arm_b)
    for j,t in enumerate(tasks):
        col=[r[j] for r in diffs]; m=sum(col)/n
        sd=math.sqrt(sum((c-m)**2 for c in col)/(n-1)); h=T95[n-1]*sd/math.sqrt(n)
        print('  %-40s %+.4f [%+.4f; %+.4f]'%(t[:40], m, m-h, m+h))
    mean8=[sum(r)/8 for r in diffs]; m=sum(mean8)/n; sd=math.sqrt(sum((c-m)**2 for c in mean8)/(n-1)); h=T95[11]*sd/math.sqrt(n)
    print('  mean8 %+.4f [%+.4f; %+.4f]'%(m,m-h,m+h))
