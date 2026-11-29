"""CHILD-02: пилот против архива той же ветви — по ветвям, общим с CHILD-01 (сиды 100–119) и CHILD-01R (сиды 120–139).
Правило CLAUDE.md: «пилот до PREREG сверять с архивом той же ветви, если он есть». Вердиктов нет: это проверка, что мир пилота тот же.
  python3 pilot_vs_archive.py <pilot_results.json> <child01_results.json CHILD-01> <child01_results.json CHILD-01R> <каталог вывода>"""
import json, os, sys
P = json.load(open(sys.argv[1])); ARCH = {'CHILD-01': json.load(open(sys.argv[2])), 'CHILD-01R': json.load(open(sys.argv[3]))}; outdir = sys.argv[4]
pairs = [('R1_alt_dose_slope_with_RND', 'P1a_dose_slope'), ('D2_truth_ALT50_minus_NOISE50', 'P3_truth_ALT50_vs_NOISE50'), ('D3c_purge_NOISE50_minus_ALT50', 'P4_purge_NOISE50_minus_ALT50')]
out = dict(checks=[], dose_curve_W_ind={}, T_ind_levels={})
for pk, ak in pairs:
    row = dict(pilot_key=pk, archive_key=ak, pilot=dict(mean=P[pk]['mean'], ci95=P[pk].get('ci95'), seeds=P[pk]['seeds']))
    for nm, a in ARCH.items():
        lo, hi = a[ak]['ci95']; row[nm] = dict(mean=a[ak]['mean'], ci95=[lo, hi], seeds=a[ak]['seeds'], pilot_mean_inside_ci=bool(lo <= P[pk]['mean'] <= hi))
    plo, phi = P[pk]['ci95']; row['archive_means_inside_pilot_ci'] = [bool(plo <= ARCH[nm][ak]['mean'] <= phi) for nm in ARCH]
    out['checks'].append(row)
for arm in ('FIX', 'ALT_12', 'ALT_25', 'ALT_50', 'ALT_75', 'RND'):
    out['dose_curve_W_ind'][arm] = dict(pilot=P['dose_curve_W_ind'][arm], **{nm: a['dose_curve_W_ind'][arm] for nm, a in ARCH.items()})
for arm in ('FIX', 'ALT_25', 'ALT_50', 'NOISE_50', 'RND'):
    out['T_ind_levels'][arm] = dict(pilot=P['tables']['T_ind'][arm]['mean'], **{nm: a['tables']['T_ind'][arm]['mean'] for nm, a in ARCH.items()})
json.dump(out, open(os.path.join(outdir, 'pilot_vs_archive.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for r in out['checks']: print(r['pilot_key'], 'пилот', r['pilot']['mean'], r['pilot']['ci95'], '| CHILD-01', r['CHILD-01']['mean'], r['CHILD-01']['ci95'], '| CHILD-01R', r['CHILD-01R']['mean'], r['CHILD-01R']['ci95'], '| архив внутри интервала пилота:', r['archive_means_inside_pilot_ci'])
print('кривая доз W_ind:', json.dumps(out['dose_curve_W_ind'], ensure_ascii=False)); print('уровни T_ind:', json.dumps(out['T_ind_levels'], ensure_ascii=False))
