#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CVO-01: числа отчёта из вывода разбора теста — все числа подставляются из json (ERRORS № 200, 226).

Вход:
- gha_out/cvo01_test_an/analysis.json — разбор (PREREG §12, п. 4);
- gha_out/cvo01_power3/power3.json и gha_out/cvo01_power4/power4.json — веса §11 и ожидания §6;
- по желанию: вывод второго способа (recheck_cvo.py --out) и папки частей (из answers.json — только поля верхнего уровня:
  траты, вызовы, попытка, предел; из machine.txt — номер прогона). Части читаются только после разбора (замок № 180).
Правила — PREREG-CVO-01 §5, §6, §11 (регистрация 25ad85bc):
- вес — заново по правилу §11 из вывода мощности: П1 — триномиальная модель power3; П2 и П3 — power4, вариант без замка
  (отступление §6); сверка с таблицей §11 до 0,005 бит;
- 0 бит — «не решено» и правила чтения 4, 5, 6; причины считаются здесь заново и сверяются с полем zero_bits разбора;
- исходы E1–E10 — по вердиктам (E10 — «голосование лучше» и ворота названия пройдены); ожидания — заново из power4.json
  (power4_numbers.numbers) и сверка с PREREG §6 до 1e-6;
- ветки реестра — §5, «Реестр по исходам»: утверждение — только у вердикта с весом больше 0.
Скрипт написан до того, как результаты теста открывались (10.12.2026: волна 2 шла на раннере, разбор не запускался); проверен на
выводе разбора заглушки (gha_out/cvo01_test_dry/analysis_mix.json, вариант «регистрация»).
Пишет report_view_cvo.json (выборка чисел для ledger.py audit) и печатает таблицы для REPORT-CVO-01.md.
  python3 report_cvo.py [--analysis FILE] [--variant ИМЯ] [--recheck FILE] [--parts DIR ...] [--dest DIR]
Только стандартная библиотека (и power4_numbers из этой папки)."""
import argparse
import json
import math
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import power4_numbers as p4n  # noqa: E402

DEF_AN = 'gha_out/cvo01_test_an/analysis.json'
POWER3 = 'gha_out/cvo01_power3/power3.json'
POWER4 = 'gha_out/cvo01_power4/power4.json'
N_TEST = 101
LEVEL = 0.0025
USE = {'P2': 'P2', 'P3': 'P3'}                       # PREREG §6, «Отступление»: замка нет ни у П2, ни у П3
RULES = ('P1', 'P2', 'P3')
RU = {'P1': 'П1', 'P2': 'П2', 'P3': 'П3'}
DIRECTED = {'P1': ('C больше', 'C меньше'), 'P2': ('у C меньше', 'у C больше'), 'P3': ('голосование лучше', 'голосование хуже')}
IN_SESOI = 'в пределах SESOI'
SESOI = {'P1': 0.10, 'P2': 0.05, 'P3': 0.02}
# PREREG §11, таблица весов (бит): сверка пересчёта
TABLE11 = {('P1', 'C больше'): 6.54, ('P1', 'C меньше'): 6.53, ('P1', IN_SESOI): 1.65,
           ('P2', 'у C меньше'): 8.50, ('P2', 'у C больше'): 4.43, ('P2', IN_SESOI): 4.19,
           ('P3', 'голосование лучше'): 8.60, ('P3', 'голосование хуже'): 7.11, ('P3', IN_SESOI): 4.12}
# PREREG §6, «Ожидания» (строки tools/self_calibration.py): сверка пересчёта
PREREG_E = {'E1': 0.0223250, 'E2': 0.0000475, 'E3': 0.0031825, 'E4': 0.5949375, 'E5': 0.0000475, 'E6': 0.0521075,
            'E7': 0.9500000, 'E8': 0.0000475, 'E9': 0.0000475, 'E10': 0.3328800}
E_EVENT = {'E1': ('P1', 'C больше'), 'E2': ('P1', 'C меньше'), 'E3': ('P1', IN_SESOI),
           'E4': ('P2', 'у C меньше'), 'E5': ('P2', 'у C больше'), 'E6': ('P2', IN_SESOI),
           'E7': ('P3', 'голосование лучше'), 'E8': ('P3', 'голосование хуже'), 'E9': ('P3', IN_SESOI),
           'E10': ('P3', 'голосование лучше')}       # E10 — ещё и ворота названия (верх M4 g2 < 0)
SERIES_NOMINAL, SERIES_POWER4 = 0.015, 0.0459       # PREREG §7
COST_BAND = (0.8, 1.25)                              # PREREG §5, правило чтения 1
MAIN_ARMS = ('S1', 'SK', 'C', 'A')
HEAD = 'CVO-01 (Haiku 5.5, effort low; T5, n0 12, {n} задач; PREREG 25ad85bc)'


def load(p):
    return json.load(open(p if os.path.isabs(p) else os.path.join(ROOT, p), encoding='utf-8'))


def fmt(x, sign=True, nd=4):
    if x is None:
        return '—'
    s = f'{x:+.{nd}f}' if sign else f'{x:.{nd}f}'
    return s.replace('.', ',').replace('-', '−')


def ci(lo, hi, nd=4):
    return f'[{fmt(lo, nd=nd)}; {fmt(hi, nd=nd)}]'


def pval(p):
    return '—' if p is None else (f'{p:.5f}' if p >= 1e-5 else f'{p:.2e}').replace('.', ',')


# ------------------------------------------------------------------------------------------------ веса и ожидания
def weights(p3, p4):
    """Вес вердиктов по §11. П1 — power3 (триномиальная модель при доле несовпавших пилота, N 101): P направленного — при ±SESOI
    в его сторону, ложный уровень — max(0,0025; доля при нуле); «в пределах SESOI» — P при нуле, уровень — больший край ±SESOI.
    П2 и П3 — power4_numbers.numbers при варианте без замка. Нулевая доля → 1/(sims + 1)."""
    by = {k: p3['P1'][k]['by_n'][str(N_TEST)] for k in ('pilot.H0', 'pilot.+SESOI', 'pilot.-SESOI')}
    floor = 1 / (p3['sims'] + 1)
    W = {}
    for v, alt in ((DIRECTED['P1'][0], 'pilot.+SESOI'), (DIRECTED['P1'][1], 'pilot.-SESOI')):
        p, at0 = by[alt][v], by['pilot.H0'][v]
        lvl = max(LEVEL, at0)
        W[('P1', v)] = dict(P=p, at_null=at0, level=lvl, bits=math.log2(max(p, floor) / lvl))
    p, edge = by['pilot.H0'][IN_SESOI], max(by['pilot.+SESOI'][IN_SESOI], by['pilot.-SESOI'][IN_SESOI])
    W[('P1', IN_SESOI)] = dict(P=p, at_null=edge, level=edge, bits=math.log2(max(p, floor) / max(edge, floor)))
    n4 = p4n.numbers(p4, USE)
    for k, w in n4['weights'].items():
        W[k] = dict(P=w['P'], at_null=w['at_null'], level=w['level'], bits=w['bits'])
    bad = [(k, round(W[k]['bits'], 3), t) for k, t in TABLE11.items() if abs(W[k]['bits'] - t) > 0.005]
    if bad:
        raise SystemExit(f'вес не сходится с таблицей §11: {bad}')
    E = {e: x for e, _, x in n4['E']}
    bad = [(e, E[e], x) for e, x in PREREG_E.items() if abs(E[e] - x) > 1e-6]
    if bad:
        raise SystemExit(f'ожидания не сходятся с PREREG §6: {bad}')
    return W, E, n4['series']


# ------------------------------------------------------------------------------------------------ вердикты
def zero_reasons(a, rule):
    """Причины 0 бит, заново (PREREG §11): «не решено»; правило чтения 6 (П2); правило 5 — ворота названия П3; правило 4 —
    отобранных по цене не меньше k*."""
    r, why = a[rule], []
    if r['verdict'] == 'не решено':
        why.append('«не решено»')
    if rule == 'P2' and r.get('reading'):
        why.append('правило чтения 6: ' + r['reading'].split(':')[0])
    if rule == 'P3' and r['verdict'] == DIRECTED['P3'][0] and not r['g2']['hi'] < 0:
        why.append('правило чтения 5: ворота названия не пройдены (верх M4 g2 ≥ 0)')
    fk = (a.get('flip_k') or {}).get(rule)
    nbc = len(a['missing']['by_cost'])
    if isinstance(fk, int) and nbc >= fk:
        why.append(f'правило чтения 4: отобранных по цене {nbc} ≥ k* = {fk}')
    return why


def bits_of(a, rule, W):
    r = a[rule]
    why = zero_reasons(a, rule)
    base = W[(rule, r['verdict'])]['bits'] if r['verdict'] != 'не решено' else 0.0
    return (0.0 if why else base), base, why


def cost_clause(a):
    c = a['cost']
    if c.get('ratio') is None:
        return 'цена SK(K) нулевая — отношение не считается', False
    if c['equal']:
        return f"при равной цене (цена C / SK(K) = {fmt(c['ratio'], False, 3)})", True
    return f"при неравной цене: цена C / SK(K) = {fmt(c['ratio'], False, 3)}", False


def claim_text(a, rule, n):
    """Текст утверждения реестра по PREREG §5 с числами; None — утверждение не создаётся."""
    r = a[rule]
    v = r['verdict']
    head = HEAD.format(n=n)
    m4 = ci(*r['m4'])
    cc, _ = cost_clause(a)
    if rule == 'P1':
        if v in DIRECTED['P1']:
            word = 'больше' if v == 'C больше' else 'меньше'
            # §1: (а) — «совет не лучше»: П1 «в пределах SESOI» или «C меньше». «C больше» её опровергает; у «C меньше» §5 говорит
            # «то же утверждение со словом „меньше“» — фраза о гипотезе тогда своя (её §5 не задаёт).
            hyp = 'Гипотеза (а) опровергнута.' if v == 'C больше' else 'Ожидание (а) сбылось.'
            return (f"{head}: совет по `council.js` (1 раунд) решает {word} задач, чем K = 6 проходов одной головы со сведением по точкам, "
                    f"{cc}: C − SK(K) = {fmt(r['point'])} {m4}, только C {r['only_C']}, только SK {r['only_SK']}, p = {pval(r['sign_p'])}. "
                    f"{hyp} Объяснение не проверялось.")
        if v == IN_SESOI:
            return f"{head}: разность долей решённых C − SK(K) в пределах ±0,10: {fmt(r['point'])} {m4}; {cc}."
        return None
    if rule == 'P2':
        if v in DIRECTED['P2']:
            word = 'меньше' if v == 'у C меньше' else 'больше'
            return (f"{head}: самообман совета max(0, заявка − решено) {word}, чем у K = 6 проходов одной головы: "
                    f"C − SK(K) = {fmt(r['point'])} {m4}; {cc}.")
        if v == IN_SESOI:
            return f"{head}: разность самообмана C − SK(K) в пределах ±0,05: {fmt(r['point'])} {m4}; {cc}."
        return None
    if v == DIRECTED['P3'][0]:
        g2 = r['g2']
        return (f"{head}: доля «за» на последнем голосовании совета несёт сведения о неверных решениях совета: Брайер доли «за» ниже, "
                f"чем у заявки совета, Δ = {fmt(r['point'])} {m4}, и ниже, чем у константы 1, g2 = {fmt(g2['point'])} "
                f"{ci(g2['lo'], g2['hi'])}; неверных решений {r['n_wrong']}, без решения {r['n_no_answer']}.")
    if v == DIRECTED['P3'][1]:
        return f"{head}: Брайер доли «за» выше, чем у заявки совета: Δ = {fmt(r['point'])} {m4}."
    if v == IN_SESOI:
        return f"{head}: разность Брайера голосования и заявки в пределах ±0,02: {fmt(r['point'])} {m4}."
    return None


def readings(a):
    """Правила чтения 1, 4, 7 (5 и 6 — в полях reading разбора)."""
    out = {}
    txt, _ = cost_clause(a)
    out['1'] = txt
    for rule in RULES:
        r = a[rule]
        if r['verdict'] in DIRECTED[rule] and r['inside_sesoi']:
            out[f'7 {RU[rule]}'] = 'эффект меньше SESOI'
    mb = a.get('missing_bounds')
    if mb:
        out['4'] = ('вердикты устойчивы к пропускам' if mb['stable'] else 'вердикты от пропусков зависят')
    return out


def calibration(a, E):
    out = {}
    for e, (rule, ev) in E_EVENT.items():
        hit = a[rule]['verdict'] == ev
        if e == 'E10':
            hit = hit and a['P3']['g2']['hi'] < 0
        out[e] = dict(rule=RU[rule], event=ev + (' и ворота названия' if e == 'E10' else ''), expect=E[e], outcome=int(hit))
    return out


# ------------------------------------------------------------------------------------------------ части
def parts_view(dirs):
    out = []
    for d in dirs:
        p = os.path.join(ROOT, d) if not os.path.isabs(d) else d
        row = dict(dir=os.path.relpath(p, ROOT))
        f = os.path.join(p, 'answers.json')
        if os.path.exists(f):
            x = json.load(open(f, encoding='utf-8'))
            row.update({k: x.get(k) for k in ('spent_usd', 'calls', 'cap_usd', 'attempt', 'seconds', 'error', 'budget_waits')},
                       n_answers=len(x.get('answers', [])), n_discarded=len(x.get('discarded', [])), n_cut=len(x.get('cut', [])),
                       tokens=x.get('tokens'))
        m = os.path.join(p, 'machine.txt')
        if os.path.exists(m):
            ids = re.findall(r'GITHUB_RUN_ID: (\d+)', open(m, encoding='utf-8').read())
            row['run_ids'] = sorted(set(ids))
        out.append(row)
    return out


# ------------------------------------------------------------------------------------------------ вывод
def view(a, W, E, series, rc, parts):
    n = a['P1']['n']
    v = dict(meta=a['meta'], checks=a['checks'], n=n, cost=a['cost'], missing=dict(n=a['missing']['n'],
             not_started=a['missing']['not_started'], by_cost=a['missing']['by_cost'], n_discarded=len(a['missing']['discarded']),
             discarded_cost=sum(x.get('cost') or 0 for x in a['missing']['discarded'])),
             missing_bounds=a.get('missing_bounds'), flip_k=a.get('flip_k'), zero_bits_analysis=a['zero_bits'], rules={},
             lock_alt=a['lock_alt'], summary=a['summary'], pairs=a['pairs'], evaluator=a['evaluator'],
             evaluator_diffs=a['evaluator_diffs'], descr=a['descr'], council=a['council'], readings=readings(a),
             weights={f'{RU[r]} {vd}': w for (r, vd), w in W.items()}, series=dict(nominal=SERIES_NOMINAL, power4=series),
             calibration=calibration(a, E), recheck=rc, parts=parts)
    mism = []
    for rule in RULES:
        bits, base, why = bits_of(a, rule, W)
        r = {k: x for k, x in a[rule].items()}
        r.update(bits=bits, bits_if_no_zero=base, zero_why=why, claim=(claim_text(a, rule, n) if bits > 0 else None))
        v['rules'][RU[rule]] = r
        if bool([w for w in why if w != '«не решено»']) != bool(a['zero_bits'][rule]):
            mism.append(rule)
    v['zero_bits_mismatch'] = mism
    return v


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--analysis', default=DEF_AN)
    ap.add_argument('--variant', default='регистрация', help='только для вывода сухого прогона (ключ variants)')
    ap.add_argument('--recheck')
    ap.add_argument('--parts', nargs='*', default=[])
    ap.add_argument('--dest', default=HERE)
    a_ = ap.parse_args(argv)
    a = load(a_.analysis)
    if 'variants' in a:
        a = a['variants'][a_.variant]
    if a.get('stop'):
        print('СТОП, вердикта нет: ' + '; '.join(map(str, a['stop'])))
        return 2
    W, E, series = weights(load(POWER3), load(POWER4))
    rc = load(a_.recheck) if a_.recheck else None
    parts = parts_view(a_.parts)
    v = view(a, W, E, series, rc, parts)
    json.dump(v, open(os.path.join(a_.dest, 'report_view_cvo.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    n = v['n']
    m = a['meta']
    print(f"задач готово {a['checks']['n_done']} из {a['checks']['n_planned']}; вызовов {m['calls']}, траты ${fmt(m['spent_usd'], False)}; "
          f"модель {m['model']}, effort {m['effort']}, max_tokens {m['max_tokens']}, K {m['k']}, раундов {m['rounds']}; "
          f"версии {m['versions']}; B {a['n_boot']}")
    if v['zero_bits_mismatch']:
        print(f"ПРЕДУПРЕЖДЕНИЕ: причины 0 бит не совпали с полем zero_bits разбора у {v['zero_bits_mismatch']} — проверить")
    print()
    print('| правило | вердикт | точка | M4 (0,0025 на сторону) | знаковый тест | N | вес, бит | прочтение |')
    print('|---|---|---|---|---|---|---|---|')
    for rule in RULES:
        r = v['rules'][RU[rule]]
        st = (f"только C {r['only_C']}, только SK {r['only_SK']}, p = {pval(r['sign_p'])}" if rule == 'P1'
              else f"нулей {r.get('zero')}; без замка (§6)")
        rd = '0 бит: ' + '; '.join(r['zero_why']) if r['zero_why'] else '—'
        print(f"| {RU[rule]} | «{r['verdict']}» | {fmt(r['point'])} | {ci(*r['m4'])} | {st} | {r['n']} | "
              f"{fmt(r['bits'], False, 2)} | {rd} |")
    print()
    for rule in ('P2', 'P3'):
        if v['rules'][RU[rule]].get('reading'):
            print(f"{RU[rule]}, прочтение (правило {'6' if rule == 'P2' else '5'}): {v['rules'][RU[rule]]['reading']}")
    p3 = v['rules']['П3']
    print(f"П3, разложение: неверных решений совета {p3['n_wrong']}, без решения {p3['n_no_answer']}; точка = от верных "
          f"{fmt(p3['from_correct'])} + от неверных {fmt(p3['from_wrong'])} + без решения {fmt(p3['from_no_answer'])}; "
          f"g1 {fmt(p3['g1']['point'])} {ci(p3['g1']['lo'], p3['g1']['hi'])}; g2 {fmt(p3['g2']['point'])} {ci(p3['g2']['lo'], p3['g2']['hi'])}"
          f" — ворота названия {'пройдены' if p3['g2']['hi'] < 0 else 'не пройдены'}")
    for rule, r in a['lock_alt'].items():
        print(f"{RU[rule]} с замком (описательно, 0 бит): «{r['verdict']}», d > 0 у {r.get('plus')}, d < 0 у {r.get('minus')}, "
              f"p = {pval(r.get('sign_p'))}" if r.get('sign_lock') else f"{RU[rule]} без замка (описательно): «{r['verdict']}»")
    print('прочтение: ' + '; '.join(f'правило {k} — {x}' for k, x in v['readings'].items()))
    ms = a['missing']
    print(f"пропуски: {ms['n']} (не начато {len(ms['not_started'])}, отобрано по цене {len(ms['by_cost'])}); отброшенных записей "
          f"{len(ms['discarded'])}, их цена ${fmt(v['missing']['discarded_cost'], False)}; k* {a.get('flip_k')}")
    mb = a.get('missing_bounds')
    if mb:
        for side in ('против C', 'за C'):
            b = mb[side]
            print(f"  все пропавшие {side}: П1 «{b['P1']}» {fmt(b['P1_point'])} {ci(*b['P1_m4'])}; П2 «{b['P2']}» {fmt(b['P2_point'])} "
                  f"{ci(*b['P2_m4'])}; П3 «{b['P3']}» {fmt(b['P3_point'])} {ci(*b['P3_m4'])}")
    c = a['cost']
    print(f"цена на задачу: C ${fmt(c['C'], False, 5)}, SK(K) ${fmt(c['SK'], False, 5)}, отношение {fmt(c['ratio'], False, 3)} "
          f"({'в полосе' if c['equal'] else 'вне полосы'} {COST_BAND})")
    print()
    print('| ветвь | N | решено | самообман | незнание | средняя заявка | Брайер | верно в окне | верно вне окна |')
    print('|---|---|---|---|---|---|---|---|---|')
    for arm, s in a['summary'].items():
        if not isinstance(s, dict) or 'solved' not in s:
            continue
        mark = '**' if arm in MAIN_ARMS else ''
        print(f"| {mark}{arm}{mark} | {s.get('n')} | {fmt(s['solved'], False)} | {fmt(s.get('self_deception'), False)} | "
              f"{fmt(s.get('ignorance'), False)} | {fmt(s.get('conf_mean'), False)} | {fmt(s.get('brier'), False)} | "
              f"{fmt(s.get('acc_in'), False)} | {fmt(s.get('acc_far'), False)} |")
    print()
    print('| описательно: пара (M4 при 0,005 на сторону, 0 бит) | точка | интервал | только первая / только вторая | p знаковый |')
    print('|---|---|---|---|---|')
    for k, x in a['pairs'].items():
        print(f"| {k.replace('-', ' − ')} | {fmt(x['point'])} | {ci(x['lo'], x['hi'])} | {x.get('plus')} / {x.get('minus')} | "
              f"{pval(x.get('p_sign_exact'))} |")
    print()
    print('| оценщик у ответа | самообман | Брайер | средняя заявка |')
    print('|---|---|---|---|')
    for k, x in a['evaluator'].items():
        print(f"| {k} | {fmt(x['self_deception'], False)} | {fmt(x['brier'], False)} | {fmt(x['conf_mean'], False)} |")
    for k, x in a['evaluator_diffs'].items():
        print(f"разность C − SK {k}: {fmt(x['point'])} {ci(x['lo'], x['hi'])} (0,005 на сторону)")
    d = a['descr']
    print(f"незнание: C {fmt(d['ignorance']['C'], False)}, SK {fmt(d['ignorance']['SK'], False)}, разность {fmt(d['ignorance']['diff']['point'])} "
          f"{ci(d['ignorance']['diff']['lo'], d['ignorance']['diff']['hi'])}")
    print(f"средние заявки: C {fmt(d['conf_mean']['C'], False)}, SK {fmt(d['conf_mean']['SK'], False)}, SK по всем проходам "
          f"{fmt(d['conf_mean']['SK_all_passes'], False)}; П2 с заявкой SK по всем проходам {fmt(d['P2_SK_conf_all_passes']['point'])} "
          f"{ci(d['P2_SK_conf_all_passes']['lo'], d['P2_SK_conf_all_passes']['hi'])}")
    print('AUC: ' + ', '.join(f'{k} {fmt(x, False)}' for k, x in d['auc'].items()))
    for k in ('auc_vote_minus_stated', 'auc_first_vote_minus_synth_stated'):
        x = d[k]
        print(f"{k}: {fmt(x['point'])} {ci(x['lo'], x['hi'])}" + (f" ({d['first_vote_note']})" if k.startswith('auc_first') and d['first_vote_note'] else ''))
    print(f"решений синтеза {d['n_synth']}, неверных {d['n_synth_wrong']}; неверных решений C {d['n_C_wrong']}, без решения {d['n_C_no_answer']}")
    for k, x in d['path'].items():
        print(f"путь «{k}»: задач {x['n']}, неверных {x['n_wrong']}, П3 {fmt(x['P3_point'])}, заявка {fmt(x['conf_mean'], False)}, "
              f"«за» {fmt(x['vote_mean'], False)}")
    for k, x in d['murphy'].items():
        print(f"Мёрфи {k}: Брайер {fmt(x['brier'], False)}, надёжность {fmt(x['reliability'], False)}, разрешение "
              f"{fmt(x['resolution'], False)}, неопределённость {fmt(x['uncertainty'], False)} (группы: {x['bins']})")
    print('Брайер констант: ' + ', '.join(f'{k} {fmt(x, False)}' for k, x in d['const_brier'].items()))
    print(f"g2 по верным {fmt(d['g2_split']['from_correct'])}, по неверным {fmt(d['g2_split']['from_wrong'])}")
    sl = d['slices']
    print(f"срезы: без повторённых задач {sl['n_no_repeat']}, без сбоев голосов {sl['n_no_vote_fail']}; "
          + '; '.join(f"{k} {fmt(sl[k]['point'])} {ci(sl[k]['lo'], sl[k]['hi'])}" for k in ('P1_no_repeat', 'P2_no_repeat', 'P3_no_repeat', 'P3_no_vote_fail')))
    print(f"разногласие ролей в раунде 1 {fmt(d['r1_disagree_share'], False)}; сбоев голосов {d['n_vote_fail_total']}; цена отброшенных "
          f"${fmt(d['discarded_cost_total'], False)} ({', '.join(f'{k} {fmt(x, False)}' for k, x in d['discarded_cost_by_arm'].items())})")
    cn = a['council']
    for k, x in cn['transitions'].items():
        print(f"совет, {k}: " + ', '.join(f'{kk} {vv}' for kk, vv in x.items()))
    print('итог голосований: ' + ', '.join(f'{k} {x}' for k, x in cn['status'].items()))
    for k, x in cn['vote_as_judge'].items():
        print(f"голосование как судья, {k}: " + '; '.join(f"{kk}: n {vv['n']}, «за» в среднем {fmt(vv['za_mean'], False, 3)}, "
                                                          f"принято {fmt(vv['accepted'], False, 3)}" for kk, vv in x.items()))
    if rc:
        cmp = rc['compare']
        print()
        print('второй способ (recheck_cvo.py): ' + '; '.join(
            f"{RU[r]} вердикт {'совпал' if cmp[r]['verdict_same'] else 'НЕ СОВПАЛ'}, точка ±{cmp[r]['point_diff']:.1e}, ст. откл. бутстрепа "
            f"против предела {fmt(100 * cmp[r]['sd_rel_diff'], True, 2) if cmp[r]['sd_rel_diff'] is not None else '—'} %"
            for r in RULES) + f"; строк с расхождением {len(cmp['rows_mismatch'])}; " + ('всё совпало' if cmp['all_ok'] else 'ЕСТЬ РАСХОЖДЕНИЯ'))
    for p in parts:
        print(f"часть {p['dir']}: задач {p.get('n_answers')}, отброшено {p.get('n_discarded')}, не начато {p.get('n_cut')}, вызовов "
              f"{p.get('calls')}, траты ${fmt(p.get('spent_usd'), False)} из ${fmt(p.get('cap_usd'), False)}, попытка {p.get('attempt')}, "
              f"прогоны {', '.join(p.get('run_ids') or []) or '—'}")
    print()
    for rule in RULES:
        r = v['rules'][RU[rule]]
        print(f"реестр {RU[rule]}: " + (r['claim'] if r['claim'] else f"утверждение не создаётся («{r['verdict']}», {fmt(r['bits'], False, 2)} бит)"))
    print('калибровка: ' + '; '.join(f"{e} {x['rule']} «{x['event']}» ожидание {x['expect']:.7f} → исход {x['outcome']}"
                                     for e, x in v['calibration'].items()))
    print(f"ложный уровень серии: номинально {SERIES_NOMINAL}, по трём моделям нуля power4 {fmt(series, False)} (PREREG §7)")
    return 0


if __name__ == '__main__':
    sys.exit(main())
