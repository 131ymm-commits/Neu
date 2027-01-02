"""KID-ARCH р1, пост-хок: скорость SOCIAL-3 по сидам. speed90 — как kid/partner_read.py (шаг 90 % прироста над угадыванием от своего итога);
шаги до среднего по 8 задачам ≥ 0,90 и до 2×2 ≥ 0,6 — мои пороги, выбраны после взгляда на сводку (пост-хок)."""
import json, glob, os, re, math, statistics as st
ROOT='/home/user/Neu/gha_out'
files={}
for g in glob.glob(os.path.join(ROOT,'kpart_s*','*_s*.json')):
    if not re.search(r'/kpart_s\d+r?/', g): continue
    d=json.load(open(g)); files[(d['arm'],d['seed'])]=d
guess=[0.1357142857142857,0.2892857142857143,0.15357142857142858,0.5357142857142857,0.9107142857142857,0.30714285714285716,0.1392857142857143,0.3892857142857143]
G=sum(guess)/8
def speed(d, frac=.9):
    fin=sum(d['curve'][-1]['new_in'])/8-G
    return next(c['step'] for c in d['curve'] if sum(c['new_in'])/8-G>=frac*fin)
def reach(d, thr, task=None):
    for c in d['curve']:
        v = c['new_in'][task] if task is not None else sum(c['new_in'])/8
        if v>=thr: return c['step']
    return None
for arm in ['grow100','growr100','scratch']:
    sp=[speed(files[(arm,s)]) for s in range(12)]
    r9=[reach(files[(arm,s)],0.9) for s in range(12)]
    r2x2=[reach(files[(arm,s)],0.6,7) for s in range(12)]
    print(arm,'speed90 per seed',sp,'median',st.median(sp))
    print('   steps to mean8>=0.90', r9)
    print('   steps to 2x2>=0.6', r2x2)
