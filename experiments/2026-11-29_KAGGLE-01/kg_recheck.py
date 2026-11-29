"""KAGGLE-01: независимый пересчёт мер K1–K4 по соревнованиям другим кодом (pandas, точные нормальные квантили вместо интерполяции по сетке) и сверка с kg_analyze.py.
Написан до выгрузки тестовой части; проверен на пилоте.
  python3 kg_recheck.py <файл выгрузки .pkl> <меры kg_analyze .json> <выход .json>   → код возврата 1 при расхождении"""
import json, os, sys
from statistics import NormalDist
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); ND = NormalDist(); TOL = 2e-3
def nscore(x):
    r = pd.Series(x).rank(method='average').values; return np.array([ND.inv_cdf((v - 0.5) / len(r)) for v in r])
def one(g, higher, p):
    s = 1.0 if higher else -1.0; g = g.assign(pubo=s * g['pub'], privo=s * g['priv']); g = g.assign(d=g['pubo'] - g['privo'])
    med = g['d'].median(); sig = 1.4826 * (g['d'] - med).abs().median()
    g = g.sort_values(['TeamId', 'date'], kind='mergesort'); out = dict(teams=int(g['TeamId'].nunique()), same=float((g['pubo'] == g['privo']).mean()))
    if out['teams'] < 100 or out['same'] > 0.5 or not sig > 0: return out
    Z, ZP, N, X, Y = [], [], [], [], []
    for _, t in g.groupby('TeamId', sort=True):
        d = t['d'].values; pb = t['pubo'].values; pr = t['privo'].values; k = int(np.argmax(pb)); X.append(pb[k]); Y.append(pr[k])
        if len(d) >= 5:
            Z.append((d[k] - np.median(np.delete(d, k))) / sig); kp = int(np.argmax(pr)); ZP.append((d[kp] - np.median(np.delete(d, kp))) / sig); N.append(len(d))
    if len(Z) >= 30:
        out['K1'] = float(np.median(Z)); out['K2'] = float(np.corrcoef(nscore(Z), nscore(N))[0, 1]); out['K4'] = float(np.median(Z) * p / (1 - p) + np.median(ZP))
    xs, ys = nscore(X), nscore(Y); rho = float(np.corrcoef(xs, ys)[0, 1]); k = max(10, int(round(0.10 * len(xs)))); top = np.argsort(-xs, kind='mergesort')[:k]
    out['K3'] = float(rho * xs[top].mean() - ys[top].mean())
    return out
if __name__ == '__main__':
    x = pd.read_pickle(sys.argv[1]); s = x['subs']; A = json.load(open(sys.argv[2])); meta = {c['id']: c for c in json.load(open(os.path.join(H, 'competitions_split.json')))['competitions']}
    v = s[(~s.after) & s['pub'].notna() & s['priv'].notna() & np.isfinite(s['pub']) & np.isfinite(s['priv'])]
    bad = []; n = 0; res = {}
    for cid, g in v.groupby('CompetitionId'):
        m = meta[int(cid)]; r = one(g, m['higher_is_better'], m['public_percent'] / 100); a = A[str(int(cid))]; res[int(cid)] = r; n += 1
        p = m['public_percent'] / 100
        pairs = [('K1', a.get('K1_median_z')), ('K2', a.get('K2_spearman_z_n')), ('K3', a.get('K3_excess')), ('K4', None if 'K1_median_z' not in a else a['K1_median_z'] * p / (1 - p) + a['z_priv_median'])]
        if ('K3' in r) != bool(a.get('usable')): bad.append(f'{cid}: пригодность расходится')
        for k, av in pairs:
            if (k in r) != (av is not None): bad.append(f'{cid} {k}: есть только в одном расчёте'); continue
            if k in r and not (abs(r[k] - av) <= TOL or (r[k] != r[k] and av != av)): bad.append(f'{cid} {k}: {r[k]:.6f} против {av:.6f}')
    json.dump(dict(competitions=n, mismatches=bad, tolerance=TOL, results=res), open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=0)
    print('соревнований', n, '; расхождений с анализом:', len(bad)); [print('  ', b) for b in bad[:12]]; sys.exit(1 if bad else 0)
