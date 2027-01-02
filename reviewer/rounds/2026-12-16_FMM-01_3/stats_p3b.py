"""FMM-01 р3 проверяющего: точный перестановочный тест П3б (наш код против KM 2023, 4 прогона на формат, полный перебор 70 разбиений
на формат; совместный — 70³ разбиений со статистикой «сумма разностей средних»). Числа — из _tmp/out/fmm_p3b_*/p3b.json.
Запуск: PYTHONDONTWRITEBYTECODE=1 python3 stats_p3b.py"""
import itertools, json, os
HERE = os.path.dirname(os.path.abspath(__file__)); O = os.path.join(HERE, '_tmp', 'out'); res = {}
def diffs(o, k):
    allv = o + k; out = []
    for idx in itertools.combinations(range(8), 4):
        a = [allv[i] for i in idx]; b = [allv[i] for i in range(8) if i not in idx]
        out.append(sum(a) / 4 - sum(b) / 4)
    return out
D = {}
for f in ('444', '445', '555'):
    j = json.load(open(os.path.join(O, f'fmm_p3b_{f}', 'p3b.json'))); o, k = j['summary']['ours'], j['summary']['KM2023']
    obs = sum(o) / 4 - sum(k) / 4; ds = diffs(o, k); D[f] = (obs, ds)
    p2 = sum(1 for d in ds if abs(d) >= abs(obs) - 1e-12) / len(ds); p1 = sum(1 for d in ds if d >= obs - 1e-12) / len(ds)
    res[f] = {'ours': o, 'KM': k, 'mean_diff_ours_minus_KM': obs, 'p_two_sided_exact': round(p2, 4), 'p_one_sided_KM_better_exact': round(p1, 4)}
    print(f, res[f])
obs = sum(D[f][0] for f in D); cnt = cnt2 = tot = 0
for a in D['444'][1]:
    for b in D['445'][1]:
        for c in D['555'][1]:
            s = a + b + c; tot += 1; cnt += s >= obs - 1e-12; cnt2 += abs(s) >= abs(obs) - 1e-12
res['stratified'] = {'stat_sum_mean_diff': obs, 'p_one_sided_exact': round(cnt / tot, 4), 'p_two_sided_exact': round(cnt2 / tot, 4), 'n': tot}
print('совместно', res['stratified'])
json.dump(res, open(os.path.join(HERE, 'stats_p3b.json'), 'w'), ensure_ascii=False, indent=1)
