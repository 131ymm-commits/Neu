#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""OCFEAT-01: числа отчёта из вывода анализа теста (gha_out/ocfeat_sum_test/test.json) — все числа подставляются из json (ERRORS № 200, 226).
Вердикты, ветки реестра, совместное чтение П1 и П4, веса и исходы калибровки — по PREREG-OCFEAT-01 §5, §6, §7, §11 (регистрация 99b60e64).
Скрипт написан до того, как результаты теста открывались (02.12.2026, анализ ещё шёл на раннере); проверен на выводе анализа на заглушке.
Пишет report_view_ocfeat.json (выборка для ledger.py audit) и печатает таблицы для REPORT-OCFEAT-01.md.
  python3 report_ocfeat.py [--test FILE] [--dest DIR]"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
DEF = 'gha_out/ocfeat_sum_test/test.json'
RULES = ('П1', 'П2', 'П4')
V_CONF = 'подтверждено в среднем этих сред (на новые среды не переносится)'      # ocfeat.VERDICT[1]
V_REF = 'опровергнуто в среднем этих сред (на новые среды не переносится)'       # ocfeat.VERDICT[-1]
BITS = {'П1': (7.43, -7.44), 'П2': (7.70, -7.70), 'П4': (7.79, -7.79)}            # PREREG §11: верхняя оценка, не для реестра
EXPECT = {'E1': ('П1', V_CONF, 0.3772), 'E2': ('П1', V_REF, 0.1256), 'E3': ('П2', V_CONF, 0.9317), 'E4': ('П2', V_REF, 0.0014),
          'E5': ('П4', V_CONF, 0.9497), 'E6': ('П4', V_REF, 0.000005)}            # PREREG §6; строки tools/self_calibration.py
SERIES_FALSE = 0.015                                                               # PREREG §7: 3 · 2 · 0,0025
# PREREG §5, правило чтения 4 — совместное чтение П1 и П4 (дословно, по парам исходов)
JOINT = {
    ('П4+', 'П1−'): 'цена сдвига своя у семейства: внутри семейства одно отношение переносится, с «длины» на «тысячи» — нет (прогноз (б))',
    ('П4+', 'П1+'): 'понижение с ценой другого семейства тоже лучше POST-CV; совпадения цен двух семейств это не показывает (Δ3 — описательно)',
    ('П4+', 'П10'): 'перенос внутри семейства есть, перенос с «длины» не решён',
    ('П4−', None): 'отношение архива на свежих средах хуже POST-CV: по точке M1/M2 теста выше 0,8153 (на архиве — 0,6255; §3); Δ1 по точке тогда тоже > 0',
    ('П40', 'П1−'): 'отрицательный П1 не различает «не переносится между семействами» и «не переносится вовсе»',
}


def r4(x):
    if x is None:
        return None
    x = float(x)
    return None if not math.isfinite(x) else round(x, 4)


def fmt(x, sign=True, nd=4):
    if x is None:
        return '—'
    s = f'{x:+.{nd}f}' if sign else f'{x:.{nd}f}'
    return s.replace('.', ',').replace('-', '−')


def ci(c):
    return f'[{fmt(c[0])}; {fmt(c[1])}]'


def side(verdict):
    """Сторона решающего исхода. «подтверждено» и «опровергнуто» без оговорки при PART_B_ACTIVE = нет недостижимы (PREREG §5) —
    если встретятся, main печатает предупреждение; сторона та же."""
    return '+' if verdict in (V_CONF, 'подтверждено') else ('−' if verdict in (V_REF, 'опровергнуто') else '0')


def mean_view(e):
    return dict(delta=r4(e['delta']), ci=[r4(x) for x in e['ci']], n_envs=e['n_envs'], boot_sd=r4(e.get('boot_sd')), boot_shift=r4(e.get('boot_shift')),
                n_boot_dropped=e.get('n_boot_dropped'), median=r4(e.get('median')), trimmed=r4(e.get('trimmed')), n_neg=e.get('n_neg'), n_pos=e.get('n_pos'))


def view(res):
    v = dict(B=res['B'], seed=res['seed'], level=res['level'], z=r4(res['z']), m=res['m'], r_L=r4(res['r_L']), r_T=r4(res['r_T']), r_L1=r4(res['r_L1']),
             r_fix=res['r_fix'], part_b_active=res['part_b_active'], crowd=res['crowd_effective'], crowd_dropped=res['crowd_dropped'],
             head_errors=len(res.get('head_errors') or []), method=dict(ok=res['method']['ok'], n_envs=res['method']['n_envs'], n_valid=res['method']['n_valid']),
             seconds=res['seconds'], rules={}, descr={}, heterogeneity={})
    for rule in RULES:
        e = res['rules'][rule]
        w = mean_view(e)
        w.update(verdict=e['verdict'], verdict_rule=e.get('verdict_rule'), code=e.get('code'), part_a=e.get('part_a'), guard=e.get('guard'),
                 t_envs=r4(e.get('t_envs')), t_crit=r4(e.get('t_crit')), b=e.get('b'), label=e.get('label'))
        gi = e.get('guard_info') or {}
        if gi:
            mw = [x for x in (gi.get('mean_without') or {}).values() if x is not None]
            w['guard_info'] = dict(holds=gi.get('holds'), n_same_sign=gi.get('n_same_sign'), n=gi.get('n'),
                                   without_min=r4(min(mw)) if mw else None, without_max=r4(max(mw)) if mw else None)
        if 'below_edge' in e:
            be = e['below_edge']
            w['below_edge'] = dict(edge=r4(be['edge']), n_below=be['n_below'], n=be['n'], share=r4(be['share']))
        if 'decomposition' in e:
            dc = e['decomposition']
            w['decomposition'] = dict(delta2=r4(dc['delta2']), delta1=r4(dc['delta1']), post_minus_agree=r4(dc['post_minus_agree']),
                                      ci_post_minus_agree=[r4(x) for x in dc['ci_post_minus_agree']], gap=dc['gap'],
                                      T_POST_CV=r4(dc['T_POST_CV']), T_AGREE=r4(dc['T_AGREE']))
        v['rules'][rule] = w
    for k, e in (res.get('descr') or {}).items():
        if isinstance(e, dict) and 'delta' in e:
            v['descr'][k] = mean_view(e)
    for rule, h in (res.get('heterogeneity') or {}).items():
        v['heterogeneity'][rule] = dict(Q=r4(h.get('Q')), df=h.get('df'), p_chi2=r4(h.get('p_chi2')))
    idc = res.get('id_control') or {}
    ds = [x['d'] for x in idc.values()]
    v['id_control'] = dict(n_envs=len(ds), n_feat_worse=int(sum(d > 0 for d in ds)), mean_d=r4(sum(ds) / len(ds)) if ds else None,
                           min_d=r4(min(ds)) if ds else None, max_d=r4(max(ds)) if ds else None)
    ed = res.get('edges') or {}
    v['edges'] = dict(edge_L=r4(ed.get('edge_L')), edge_T=r4(ed.get('edge_T')), edge_L1=r4(ed.get('edge_L1')))
    if res.get('r0'):
        r0 = res['r0']
        v['r0'] = dict(r0=r4(r0['r0']), ci=[r4(x) for x in r0['ci']], level=r0.get('level'), M1_over_M2=r4(r0.get('M1_over_M2')), n_envs=r0.get('n_envs'))
    v['murphy'] = {e: {k: r4(x) for k, x in mu.items()} for e, mu in (res.get('murphy') or {}).items()}
    v['strata'] = {s: dict(X=st['X'], n=st['n'], stats={k: dict(delta=r4(x['delta']), ci=[r4(c) for c in x['ci']]) for k, x in st['stats'].items()})
                   for s, st in (res.get('strata') or {}).items()}
    return v


def registry(v):
    """Ветки реестра PREREG §5 по трём правилам; совместное чтение П1 и П4 (правило 4); веса §11; исходы E1–E6 §6."""
    out = dict(claims=[], joint=None, weights={}, calibration={})
    for rule in RULES:
        vd = v['rules'][rule]['verdict']
        st = 'подтверждено' if vd == V_CONF else ('опровергнуто' if vd == V_REF else None)
        out['weights'][rule] = (BITS[rule][0] if st == 'подтверждено' else (BITS[rule][1] if st == 'опровергнуто' else 0.0))
        if st:
            out['claims'].append(dict(rule=rule, status=st))
    s1, s4 = side(v['rules']['П1']['verdict']), side(v['rules']['П4']['verdict'])
    k4, k1 = f'П4{s4}', f'П1{s1}'
    out['joint'] = JOINT.get((k4, k1)) or JOINT.get((k4, None))
    out['joint_key'] = [k4, k1]
    out['joint_in_claim'] = bool(s1 != '0' and s4 != '0')                       # PREREG §5: «если решены и П1, и П4»
    for eid, (rule, ev, p) in EXPECT.items():
        out['calibration'][eid] = dict(rule=rule, event=ev, expect=p, outcome=int(v['rules'][rule]['verdict'] == ev))
    out['series_false_level'] = SERIES_FALSE
    out['weights_note'] = 'верхняя оценка, не для реестра (PREREG §11): в journal/support_bits.json не идёт'
    return out


def main(a):
    p = a[a.index('--test') + 1] if '--test' in a else DEF
    dest = a[a.index('--dest') + 1] if '--dest' in a else HERE
    res = json.load(open(p if os.path.isabs(p) else os.path.join(ROOT, p), encoding='utf-8'))
    v = view(res)
    reg = registry(v)
    json.dump(dict(test=v, registry=reg), open(os.path.join(dest, 'report_view_ocfeat.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    m = v['method']
    print(f"проверка метода: годных сред {m['n_valid']} из {m['n_envs']} ({'в порядке' if m['ok'] else 'НЕ ПРОШЛА'}); толпа {len(v['crowd'])} голов, "
          f"выбыли {len(v['crowd_dropped'] or [])}, ошибок загрузки {v['head_errors']}; B {v['B']}, зерно {v['seed']}; {v['seconds']} с")
    for rule in RULES:
        if v['rules'][rule]['verdict'] in ('подтверждено', 'опровергнуто'):
            print(f"ПРЕДУПРЕЖДЕНИЕ: {rule} — «{v['rules'][rule]['verdict']}» без оговорки; при части Б не активной это недостижимо (PREREG §5) — проверить")
    print()
    print('| правило | статистика | Δ | M4 (0,0025 на сторону) | предохранитель «без одной среды» | t по средам (крит.; часть Б не активна) | вердикт |')
    print('|---|---|---|---|---|---|---|')
    for rule in RULES:
        e = v['rules'][rule]
        gi = e.get('guard_info') or {}
        g = (f"{'держится' if gi.get('holds') else 'не держится'}; средние без одной среды от {fmt(gi.get('without_min'))} до {fmt(gi.get('without_max'))}"
             if gi else '—')
        print(f"| {rule} | {e['label']} | {fmt(e['delta'])} | {ci(e['ci'])} | {g} | {fmt(e['t_envs'], nd=2)} ({fmt(e['t_crit'], False, 3)}) | {e['verdict']} |")
    print()
    for rule in RULES:
        e = v['rules'][rule]
        print(f"{rule}: сред {e['n_envs']}, ниже нуля {e['n_neg']}, выше {e['n_pos']}; медиана {fmt(e['median'])}, усечённое среднее {fmt(e['trimmed'])}; "
              f"ст. откл. повторов {fmt(e['boot_sd'], False)}, сдвиг повторов {fmt(e['boot_shift'])}; выпало повторов {e['n_boot_dropped']}"
              + (f"; r*_e ниже кромки {fmt(e['below_edge']['edge'], False)}: {e['below_edge']['n_below']} из {e['below_edge']['n']}" if 'below_edge' in e else '')
              + (f"; вердикт правила до проверки метода: {e['verdict_rule']}" if e.get('verdict_rule') else ''))
    dc = v['rules']['П2'].get('decomposition')
    if dc:
        print(f"П2: Δ2 = Δ1 + [Брайер(POST-CV) − Брайер(AGREE)]: {fmt(dc['delta2'])} = {fmt(dc['delta1'])} + ({fmt(dc['post_minus_agree'])}, "
              f"M4 при 0,005 {ci(dc['ci_post_minus_agree'])}); расхождение {dc['gap']}; доля верных POST-CV {fmt(dc['T_POST_CV'], False)}, AGREE {fmt(dc['T_AGREE'], False)}")
    if 'r0' in v:
        r0 = v['r0']
        print(f"r₀ = 2·M1/M2 − 1 = {fmt(r0['r0'], False)}, M4 при {fmt(r0['level'], False, 3)} {ci(r0['ci'])}; M1/M2 {fmt(r0['M1_over_M2'], False)}; кромки: "
              f"L {fmt(v['edges']['edge_L'], False)}, T {fmt(v['edges']['edge_T'], False)}, L′ {fmt(v['edges']['edge_L1'], False)}; r_L {fmt(v['r_L'], False)}, "
              f"r_T {fmt(v['r_T'], False)}, r_L′ {fmt(v['r_L1'], False)}")
    print()
    print('| описательно (M4 при 0,005 на сторону, вес 0) | Δ | интервал | медиана | сред ниже / выше нуля |')
    print('|---|---|---|---|---|')
    for k, e in v['descr'].items():
        print(f"| {k} | {fmt(e['delta'])} | {ci(e['ci'])} | {fmt(e['median'])} | {e['n_neg']} / {e['n_pos']} |")
    print()
    for e, mu in v['murphy'].items():
        print(f"Мерфи {e}: надёжность {fmt(mu.get('rel'), False)}, разрешение {fmt(mu.get('res'), False)}, неопределённость {fmt(mu.get('unc'), False)}, "
              f"внутри групп {fmt(mu.get('wb'))}, Брайер {fmt(mu.get('brier'), False)}")
    for s, st in v['strata'].items():
        print(f"страта «{s}» (X {st['X']}, сред {st['n']}): " + '; '.join(f"{k} {fmt(x['delta'])} {ci(x['ci'])}" for k, x in st['stats'].items()))
    for rule, h in v['heterogeneity'].items():
        print(f"неоднородность {rule}: Q {fmt(h['Q'], False, 2)} при {h['df']} ст. св., p {fmt(h['p_chi2'], False)}")
    ic = v['id_control']
    print(f"контроль на ID (FEAT-L против POST-CV на задачах ID): FEAT-L хуже в {ic['n_feat_worse']} средах из {ic['n_envs']}; разность Брайера "
          f"в среднем {fmt(ic['mean_d'])}, от {fmt(ic['min_d'])} до {fmt(ic['max_d'])}")
    print()
    for c in reg['claims']:
        print(f"реестр: {c['rule']} — новое утверждение, статус «{c['status']}» (текст — PREREG §5, «Реестр по исходам»)")
    if not reg['claims']:
        print('реестр: решающих исходов нет — утверждения не создаются (PREREG §5)')
    print(f"совместное чтение П1 и П4 ({' / '.join(reg['joint_key'])}): {reg['joint'] or 'строки для этой пары в PREREG нет'}"
          f"{' — в текст утверждения П1' if reg['joint_in_claim'] else ''}")
    print(f"вес: {reg['weights']} бит — {reg['weights_note']}; общий ложный уровень серии ≤ {SERIES_FALSE}")
    print('калибровка: ' + '; '.join(f"{k} ожидание {c['expect']} → исход {c['outcome']}" for k, c in reg['calibration'].items()))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
