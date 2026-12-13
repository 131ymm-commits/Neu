#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCSHUF-01: числа отчёта из вывода теста (gha_out/ocshuf_test_occor/test.json и gha_out/ocshuf_test_ocmix/test.json) — все числа
подставляются из json (ERRORS № 200, 226). Ветка реестра, чтения, вес и исходы калибровки — по PREREG §5, §6, §11 (регистрация 1ee76c22).
Скрипт написан до того, как результаты теста открывались (01.12.2026 — 02.12.2026); проверен на выводе сухого прогона (заглушка).
Пишет report_view_ocshuf.json (выборка для ledger.py audit) и печатает таблицы для REPORT-OCSHUF-01.md.
  python3 report_ocshuf.py [--occor FILE] [--ocmix FILE] [--dest DIR]"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEF = {'П1 OCCOR-01': 'gha_out/ocshuf_test_occor/test.json', 'П2 OCMIX-01': 'gha_out/ocshuf_test_ocmix/test.json'}
BITS = 8.24                     # PREREG §11: log₂(мощность при SESOI / 0,0025) по пилоту 4; «не решено» — 0 бит
EXPECT = {'П1 OCCOR-01': ('E1', 0.2368), 'П2 OCMIX-01': ('E2', 0.2368)}   # PREREG §6; строки калибровки tools/self_calibration.py
STAT = ('D7', 'D7p', 'dT', 'dC', 'D_mean', 'D_agree', 'D8', 'R1', 'R1_7', 'top10_sel')
EVAL = ('AGREE', 'LR-AGREE', 'own7_mean', 'shuf7_mean', 'mshuf7_mean', 'ONE_BEST', 'ONE_BEST_IDACC')


def r4(x):
    return None if x is None else round(float(x), 4)


def fmt(x, sign=True):
    if x is None:
        return '—'
    s = f'{x:+.4f}' if sign else f'{x:.4f}'
    return s.replace('.', ',').replace('-', '−')


def ci(c):
    return f'[{fmt(c[0])}; {fmt(c[1])}]'


def view(res):
    """Выборка чисел одного теста (округление до 4 знаков — как в тексте отчёта)."""
    v = dict(n_id=res['n_id'], n_ood=res['n_ood'], R=res['R'], B=res['B'], code=res['code'], data=res['data'], seconds=res['seconds'],
             reps_bad_lines=res.get('reps_bad_lines'), oracle_T=r4(res['oracle_T']), promote_ok=res['promote_ok'],
             reading_dT=res['reading_dT'], rep_corr_D7_D7p=r4(res['rep_corr_D7_D7p']), sd_perm_D7=r4(res['sd_perm_D7']),
             p3=dict(selfdec_both=res['p3']['selfdec_both'], share_dC=r4(res['p3']['share_dC'])),
             kinship=dict(corr=r4(res['kinship']['corr']),
                          share_mean=r4(sum(res['kinship']['share_same_family']) / len(res['kinship']['share_same_family']))))
    for k in STAT:
        e = res[k]
        v[k] = dict(point=r4(e['point']), ci_m4=[r4(x) for x in e['ci_m4']], sd=r4(e['sd']), ci_bc=[r4(x) for x in e['ci_bc']],
                    z0=r4(e['z0']), level=e['level'], share_below0=r4(e['share_below0']))
    v['D7']['verdict'] = res['D7']['verdict']
    v['D7']['equivalence_sesoi'] = res['D7']['equivalence_sesoi']
    v['D7p']['verdict'] = res['D7p']['verdict']
    v['evaluators'] = {e: {kk: r4(x) if kk != 'head' else x for kk, x in res['evaluators'][e].items()} for e in EVAL}
    v['identity_D_agree'] = r4(res['point']['D_agree'] - (res['point']['D7'] + res['point']['R1_7']))
    v['identity_D7p'] = r4(res['point']['D7p'] - (res['point']['D7'] - res['point']['D_mean']))
    return v


def branch(v):
    """Ветка реестра PREREG §5 по паре исходов D₇ и условию повышения (D₇′)."""
    (k1, a), (k2, b) = list(v.items())
    d = {a['D7']['verdict'], b['D7']['verdict']}
    p = (a['D7p']['verdict'], b['D7p']['verdict'])
    if a['D7']['verdict'] == b['D7']['verdict'] == 'больше':
        if p == ('больше', 'больше'):
            return 'promote', 'П1 и П2 «больше», у D₇′ в обоих — «больше»: новое утверждение; C-086 — «подтверждено специфично на тех же данных»'
        return 'both_more', ('П1 и П2 «больше», условие повышения не выполнено: новое утверждение узко («LR на признаках чужой головы хуже LR '
                             'на своих»); C-086 — «повторено, не установлено» с припиской по D₇′')
    if d == {'больше', 'меньше'}:
        return 'mixed', '«больше» в одном тесте, «меньше» в другом: по утверждению на тест; C-086 без изменений — «специфичность расходится по сдвигам»'
    if 'больше' in d:
        return 'one_more', '«больше» в одном тесте, «не решено» в другом: новое утверждение по тесту с «больше»; C-086 без изменений'
    if 'меньше' in d:
        return 'less', ('«меньше» в одном или обоих тестах: новое утверждение; C-086 сужается — «выигрыш неспецифичен к сведениям о собственных '
                        'совпадениях головы», с оговоркой о канале через родственника в C (PREREG §1)')
    return 'none', '«не решено» в обоих тестах: утверждение не создаётся'


def d7p_reading(verdict):
    return {'не решено': 'превосходство собственного LR над простым средним чужой строки не показано',
            'меньше': 'MEAN-SHUF₇ лучше собственного LR', 'больше': 'собственный LR лучше и простого среднего чужой строки'}[verdict]


def main(a):
    paths = dict(DEF)
    if '--occor' in a:
        paths['П1 OCCOR-01'] = a[a.index('--occor') + 1]
    if '--ocmix' in a:
        paths['П2 OCMIX-01'] = a[a.index('--ocmix') + 1]
    dest = a[a.index('--dest') + 1] if '--dest' in a else HERE
    v = {k: view(json.load(open(p if os.path.isabs(p) else os.path.join(ROOT, p), encoding='utf-8'))) for k, p in paths.items()}
    br, br_text = branch(v)
    out = dict(tests=v, branch=br, branch_text=br_text, weight_bits=(BITS if any(x['D7']['verdict'] != 'не решено' for x in v.values()) else 0.0),
               calibration={EXPECT[k][0]: dict(expect=EXPECT[k][1], outcome=int(x['D7']['verdict'] == 'больше')) for k, x in v.items()},
               d7p_readings={k: d7p_reading(x['D7p']['verdict']) for k, x in v.items()})
    json.dump(out, open(os.path.join(dest, 'report_view_ocshuf.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('| тест | D₇ | M4 (0,0025) | вердикт | D₇′ | M4 | вердикт | повышение по тесту |')
    print('|---|---|---|---|---|---|---|---|')
    for k, x in v.items():
        print(f"| {k} | {fmt(x['D7']['point'])} | {ci(x['D7']['ci_m4'])} | {x['D7']['verdict']} | {fmt(x['D7p']['point'])} | "
              f"{ci(x['D7p']['ci_m4'])} | {x['D7p']['verdict']} | {'да' if x['promote_ok'] else 'нет'} |")
    print()
    print('| тест | ΔT | ΔC | доля ΔC (П3) | D_mean | D_agree | D₈ | R1 | R1₇ | z0 D₇ | BC D₇ | «разницы нет» |')
    print('|---|---|---|---|---|---|---|---|---|---|---|---|')
    for k, x in v.items():
        print(f"| {k} | {fmt(x['dT']['point'])} {ci(x['dT']['ci_m4'])} | {fmt(x['dC']['point'])} {ci(x['dC']['ci_m4'])} | "
              f"{fmt(x['p3']['share_dC'], False)} | {fmt(x['D_mean']['point'])} | {fmt(x['D_agree']['point'])} | {fmt(x['D8']['point'])} | "
              f"{fmt(x['R1']['point'])} | {fmt(x['R1_7']['point'])} | {fmt(x['D7']['z0'])} | {ci(x['D7']['ci_bc'])} | "
              f"{'да' if x['D7']['equivalence_sesoi'] else 'нет'} |")
    print()
    print('| тест | ' + ' | '.join(EVAL) + ' | оракул T |')
    print('|---|' + '---|' * (len(EVAL) + 1))
    for k, x in v.items():
        print(f"| {k} | " + ' | '.join(fmt(x['evaluators'][e]['ioi'], False) for e in EVAL) + f" | {fmt(x['oracle_T'], False)} |")
    print()
    for k, x in v.items():
        print(f"{k}: n {x['n_id']} + {x['n_ood']}; код {x['code']}, данные {x['data']}; {x['seconds']} с; чтение ΔT: {x['reading_dT']}; "
              f"D₇′: {out['d7p_readings'][k]}; родство: доля {fmt(x['kinship']['share_mean'], False)}, корреляция {fmt(x['kinship']['corr'])}; "
              f"тождества D_agree − (D₇ + R1₇) = {x['identity_D_agree']}, D₇′ − (D₇ − D_mean) = {x['identity_D7p']}; битых строк повторов "
              f"{x['reps_bad_lines']}")
    print(f"ветка реестра: {br} — {br_text}")
    print(f"вес опоры: {out['weight_bits']} бит (П1 и П2 — одна группа опор); калибровка: {out['calibration']}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
