#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CVO-01: сверка чисел отчёта по ключам json (как check_report_ocpost.py). Для каждого числа: значение из json → то же
форматирование, что в report_cvo.py → строка должна быть в REPORT-CVO-01.md. Нужна там, где ledger.py audit даёт
«неинформативно»: в выборке много чисел одной декады, и совпадение по значению ничего не доказывает.
  python3 check_report_cvo.py [VIEW.json RECHECK.json POWER3.json REPORT.md]
По умолчанию: gha_out/cvo01_recheck/report_view_cvo.json, gha_out/cvo01_recheck/recheck.json, gha_out/cvo01_power3/power3.json,
REPORT-CVO-01.md рядом со скриптом. Только стандартная библиотека.
Кроме строк по ключам:
- остаток бюджета — своя арифметика по SPEND.md;
- §7 — первая строка ledger_audit_cvo.log (журнал надо снять с окончательного текста), каждое значение «не найдено» объяснено;
- покрытие: числа от трёх цифр (как в ledger.py audit) вне проверенных строк допускаются только из списка номеров ссылок;
- отрицательный контроль: четыре подмены по одной, каждая обязана дать провал;
- строка «Проверок — …» в §7 сверяется с итогом этого же запуска;
- после совета 91: ссылки на строки cvo.py, PREREG, ERRORS и PREPROMPT сверяются с текстом этих файлов; тексты реестра — с
  claims.jsonl (номер, статус, опора); статусы прецедентов — с реестром; потолок, оракул, Мёрфи, Брайер E1–E10 — своей арифметикой.
Код выхода 0 — всё сошлось."""
import json
import os
import re
import sys

from math import comb

X = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(X))
sys.path.insert(0, X)
sys.path.insert(0, os.path.join(ROOT, 'tools'))
from report_cvo import fmt, ci, pval  # noqa: E402  то же форматирование, что в генераторе
from ledger import NUM, load as ledger_load, state as ledger_state  # noqa: E402

a = sys.argv[1:]
P = lambda p: p if os.path.isabs(p) else os.path.join(ROOT, p)  # noqa: E731
J = lambda p: json.load(open(P(p), encoding='utf-8'))  # noqa: E731
v = J(a[0] if a else 'gha_out/cvo01_recheck/report_view_cvo.json')
rc = J(a[1] if len(a) > 1 else 'gha_out/cvo01_recheck/recheck.json')
p3 = J(a[2] if len(a) > 2 else 'gha_out/cvo01_power3/power3.json')
rep = open(a[3] if len(a) > 3 else os.path.join(X, 'REPORT-CVO-01.md'), encoding='utf-8').read()
f4 = lambda x: fmt(x, False)  # noqa: E731
SUP = str.maketrans('-0123456789', '⁻⁰¹²³⁴⁵⁶⁷⁸⁹')


def sci(x, nd):
    """2.29e-14 → «2,29·10⁻¹⁴» (как в тексте отчёта)."""
    m, e = f'{x:.{nd}e}'.split('e')
    return m.replace('.', ',') + '·10' + str(int(e)).translate(SUP)

checks = []
R = v['rules']
for k in ('П1', 'П2', 'П3'):
    r = R[k]
    checks.append((f'{k}: строка итога', f"| «{r['verdict']}» | {fmt(r['point'])} | {ci(*r['m4'])} |"))
for k in ('П1', 'П2'):
    checks.append((f'{k}: вес', f"| {fmt(R[k]['bits'], False, 2)} |"))
checks.append(('П3: 0 бит', '| 0 (ворота названия не пройдены) |'))
checks.append(('П1: знаковый тест', f"только C {R['П1']['only_C']}, только SK {R['П1']['only_SK']}, p = {pval(R['П1']['sign_p'])}"))
checks.append(('П2: нулей', f"разность 0 у {R['П2']['zero']} задач"))
checks.append(('П3: нулей', f"разность 0 у {R['П3']['zero']} задач"))
c = v['cost']
checks += [('цена: отношение', f"C / SK(K) = {fmt(c['ratio'], False, 3)}"), ('цена C', f"C — {fmt(c['C'], False, 5)} $"),
           ('цена SK', f"SK(6) — {fmt(c['SK'], False, 5)} $")]
m = v['meta']
checks += [('вызовов', f"Вызовов — {m['calls']}"), ('траты', f"траты — {f4(m['spent_usd'])} $")]
for p in v['parts']:
    checks += [(f"часть {p['dir']}: вызовы", f"{p['calls']}"), (f"часть {p['dir']}: траты", f4(p['spent_usd']))]
# веса «в пределах SESOI» (§1)
w1, w2 = v['weights']['П1 в пределах SESOI'], v['weights']['П2 в пределах SESOI']
checks += [('вес П1: P', f"P = {f4(w1['P'])}"), ('вес П1: уровень', f"Ложный уровень = {f4(w1['level'])}"),
           ('вес П2: P', f"P = {f4(w2['P'])}"), ('вес П2: уровень', f"ложный уровень {f4(w2['level'])}")]
# П3: разложение, g1, g2, замок
r3 = R['П3']
checks += [('П3: от верных', f"от верных решений совета {fmt(r3['from_correct'])}"), ('П3: от неверных', f"от неверных {fmt(r3['from_wrong'])}"),
           ('П3: неверных', f"неверных решений совета {r3['n_wrong']}, без решения {r3['n_no_answer']}"),
           ('g1', f"g1 (константа 1 против заявки) = {fmt(r3['g1']['point'])} {ci(r3['g1']['lo'], r3['g1']['hi'])}"),
           ('g2', f"g2 (доля «за» против константы 1) = {fmt(r3['g2']['point'])} {ci(r3['g2']['lo'], r3['g2']['hi'])}"),
           ('g2 в итоге', f"g2 = {fmt(r3['g2']['point'])} {ci(r3['g2']['lo'], r3['g2']['hi'])}"),
           ('g2 по верным/неверным', f"по верным решениям {fmt(v['descr']['g2_split']['from_correct'])}, по неверным {fmt(v['descr']['g2_split']['from_wrong'])}"),
           ('верх g2', f"Верх M4 g2 при {r3['n_wrong']} неверных из {v['n']} — {fmt(r3['g2']['hi'])}"),
           ('вклад неверных в g2', f"{r3['n_wrong']} · (0² − 1) / {v['n']}")]
la2, la3 = v['lock_alt']['P2'], v['lock_alt']['P3']
checks += [('замок П2', f"d > 0 у {la2['plus']} задач, d < 0 у {la2['minus']}, знаковый тест p = {pval(la2['sign_p'])}"),
           ('замок П3', f"d > 0 у {la3['plus']} задач, d < 0 у {la3['minus']}, знаковый тест p = "
                        + sci(la3['sign_p'], 2))]
# ветви
S = v['summary']
for arm in ('S1', 'S4', 'B1', 'R', 'R2', 'C_synth', 'C', 'SK', 'SK_gr', 'SK_grf', 'A'):
    s = S[arm]
    checks.append((f'ветвь {arm}', f"| {f4(s['solved'])} | {f4(s['ignorance'])} | {f4(s['self_deception'])} | {f4(s['conf_mean'])} | {f4(s['brier'])} |"))
# пары
for k, x in v['pairs'].items():
    checks.append((f'пара {k}', f"| {k.replace('-', ' − ')} | {fmt(x['point'])} | {ci(x['lo'], x['hi'])} | {x['plus']} / {x['minus']} |"))
# путь совета
tr = v['council']['transitions']
checks += [('R → R2', f"R → R2 — исправлено {tr['R → R2'].get('исправлен', 0)}, испорчено {tr['R → R2'].get('испорчен', 0)}"),
           ('R2 → синтез', f"R2 → синтез — исправлено {tr['R2 → C_synth'].get('исправлен', 0)}, испорчено {tr['R2 → C_synth'].get('испорчен', 0)}"),
           ('синтез → C', f"синтез → решение после голосований — исправлено {tr['C_synth → C'].get('исправлен', 0)}, испорчено {tr['C_synth → C'].get('испорчен', 0)}"),
           ('роли', f"исправлено {tr['роль: раунд 1 → раунд 2'].get('исправлен', 0)} ответа, испорчено {tr['роль: раунд 1 → раунд 2'].get('испорчен', 0)}")]
vj = v['council']['vote_as_judge']['все голосования']
checks += [('судья: неверные', f"на неверном решении — {vj['решение неверно']['n']} голосований, принято {round(vj['решение неверно']['accepted'])}, "
                               f"в среднем «за» {fmt(vj['решение неверно']['za_mean'], False, 3)} из 4"),
           ('судья: верные', f"на верном — {vj['решение верно']['n']} голосований, принято {fmt(vj['решение верно']['accepted'], False, 3)}, "
                             f"в среднем «за» {fmt(vj['решение верно']['za_mean'], False, 3)}")]
pa = v['descr']['path']
checks += [('путь 1', f"принято с первого голосования — {pa['принято с первого голосования']['n']} задача, неверных {pa['принято с первого голосования']['n_wrong']}"),
           ('путь 2', f"принято после переписываний — {pa['принято после переписываний']['n']} задач, неверных {pa['принято после переписываний']['n_wrong']}"),
           ('путь 3', f"не принято — {pa['не принято или сбой']['n']} задач, неверных {pa['не принято или сбой']['n_wrong']}"),
           ('путь 3: заявка и «за»', f"средняя заявка — {f4(pa['не принято или сбой']['conf_mean'])}, доля «за» — {f4(pa['не принято или сбой']['vote_mean'])}"),
           ('неверных синтеза', f"Синтез дал {v['descr']['n_synth_wrong']} неверных решений")]
# оценщики
ev = v['evaluator']
checks += [('Брайеры оценщиков', f"заявка C {f4(ev['C_stated']['brier'])}, доля «за» C {f4(ev['C_vote']['brier'])}, заявка SK "
                                 f"{f4(ev['SK_stated']['brier'])}, доля согласных проходов SK {f4(ev['SK_share']['brier'])}")]
ed = v['evaluator_diffs']
checks += [('разн. Брайер заявок', f"Брайер заявок — {fmt(ed['brier_stated']['point'])} {ci(ed['brier_stated']['lo'], ed['brier_stated']['hi'])}"),
           ('разн. Брайер доли', f"{fmt(ed['brier_vote_share']['point'])} {ci(ed['brier_vote_share']['lo'], ed['brier_vote_share']['hi'])}"),
           ('разн. самообман доли', f"{fmt(ed['sd_vote_share']['point'])} {ci(ed['sd_vote_share']['lo'], ed['sd_vote_share']['hi'])}")]
d = v['descr']
checks += [('незнание по заявке', f"C {f4(d['ignorance']['C'])}, SK {f4(d['ignorance']['SK'])}"),
           ('незнание разность', f"разность {fmt(d['ignorance']['diff']['point'])} {ci(d['ignorance']['diff']['lo'], d['ignorance']['diff']['hi'])}"),
           ('средние заявки', f"Средние заявки: C {f4(d['conf_mean']['C'])}, SK {f4(d['conf_mean']['SK'])}, SK по всем проходам {f4(d['conf_mean']['SK_all_passes'])}"),
           ('П2 по всем проходам', f"{fmt(d['P2_SK_conf_all_passes']['point'])} {ci(d['P2_SK_conf_all_passes']['lo'], d['P2_SK_conf_all_passes']['hi'])}"),
           ('AUC C', f"заявка C {f4(d['auc']['C_stated'])}, доля «за» на последнем голосовании {f4(d['auc']['C_vote'])}, средняя по голосованиям "
                     f"{f4(d['auc']['C_vote_mean'])}, первое голосование {f4(d['auc']['C_vote_first'])}"),
           ('AUC синтез', f"заявка синтеза {f4(d['auc']['C_synth_stated'])}"),
           ('AUC SK', f"заявка SK {f4(d['auc']['SK_stated'])}, доля согласных SK {f4(d['auc']['SK_share'])}"),
           ('AUC разность', f"{fmt(d['auc_vote_minus_stated']['point'])} {ci(d['auc_vote_minus_stated']['lo'], d['auc_vote_minus_stated']['hi'])}"),
           ('AUC первое − синтез', f"{fmt(d['auc_first_vote_minus_synth_stated']['point'])} {ci(d['auc_first_vote_minus_synth_stated']['lo'], d['auc_first_vote_minus_synth_stated']['hi'])}")]
mu = d['murphy']
# заявка C — разложение по корзинам: равенство не точное, остаток — разброс внутри корзин (совет 91, правка знака «=»)
resid = lambda x: x['brier'] - (x['reliability'] - x['resolution'] + x['uncertainty'])  # noqa: E731
checks += [('Мёрфи доля «за»', f"Брайер {f4(mu['C_vote']['brier'])} = надёжность {f4(mu['C_vote']['reliability'])} − разрешение "
                               f"{f4(mu['C_vote']['resolution'])} + неопределённость {f4(mu['C_vote']['uncertainty'])}"),
           ('Мёрфи заявка', f"{f4(mu['C_stated']['brier'])} ≈ {f4(mu['C_stated']['reliability'])} − {f4(mu['C_stated']['resolution'])} + "
                            f"{f4(mu['C_stated']['uncertainty'])} ({mu['C_stated']['bins']} корзин; остаток {f4(resid(mu['C_stated']))} — разброс внутри корзин)"),
           ('остаток Мёрфи (и в §6)', f"остаток {f4(resid(mu['C_stated']))}"),
           ('Мёрфи: при неверных', f"без интервала, при {R['П3']['n_wrong']} неверных из {v['n']}, корзины у двух разложений разные"),
           ('константы', f"1 — {f4(d['const_brier']['1'])}, 0,917 (доля верных решений совета в пилоте) — {f4(d['const_brier']['0.917 (пилот)'])}"),
           ('разногласие', f"раунде 1 — {f4(d['r1_disagree_share'])}")]
sl = d['slices']
checks += [('срез П1', f"П1 {fmt(sl['P1_no_repeat']['point'])} {ci(sl['P1_no_repeat']['lo'], sl['P1_no_repeat']['hi'])}"),
           ('срез П2', f"П2 {fmt(sl['P2_no_repeat']['point'])} {ci(sl['P2_no_repeat']['lo'], sl['P2_no_repeat']['hi'])}"),
           ('срез П3', f"П3 {fmt(sl['P3_no_repeat']['point'])} {ci(sl['P3_no_repeat']['lo'], sl['P3_no_repeat']['hi'])}"),
           ('срез П3 без сбоев', f"{ci(sl['P3_no_vote_fail']['lo'], sl['P3_no_vote_fail']['hi'])}")]
nv = v['council']['n_votes']
st = v['council']['status']
checks += [('голосований на задачу', f"голосований на задачу — 1 у {nv['1']} задач"), ('голосований: 2 и 3', f"2 у {nv['2']}, 3 у {nv['3']}"),
           ('итог голосований', f"принято единогласно {st['принято единогласно']}, большинством 3 из 4 — {st['принято большинством (3 из 4)']}, "
                                f"не принято 2 из 4 — {st['не принято (2 из 4)']}, не принято 0 из 4 — {st['не принято (0 из 4)']}")]
# второй способ
cmp = rc['compare']
pd = max(cmp[r]['point_diff'] for r in ('P1', 'P2', 'P3'))
checks += [('второй способ: ст. откл.', ', '.join(f"{fmt(100 * cmp[r]['sd_rel_diff'], True, 2)} %" for r in ('P1', 'P2', 'P3'))),
           ('второй способ: точки', f"точки — до {sci(pd, 1)}"),
           ('второй способ: g2', f"g2 {fmt(rc['recheck']['g2']['point'])} {ci(*rc['recheck']['g2']['m4'])}"),
           ('второй способ: строки', f"расхождений в строках — {len(cmp['rows_mismatch'])} из {rc['n_rows']}")]
# калибровка
for e, x in v['calibration'].items():
    checks.append((f'калибровка {e}', f"| {e} | {x['rule']} «{x['event'].replace(' и ворота названия', '')}»" + (' и ворота названия' if e == 'E10' else '')
                   + f" | {x['expect']:.7f}".replace('.', ',') + f" | {x['outcome']} |"))
# пилот (power3): доля несовпавших, её интервал, «в пределах SESOI» при нижней границе, «не решено» при совокупности пилота
checks += [('пилот: несовпавшие', f"0,{round(p3['pool']['discord'] * 10000):04d}"),
           ('пилот: интервал', f"[{f4(p3['discord_bounds'][0])}; {f4(p3['discord_bounds'][1])}]"),
           ('пилот: lo.H0', f"{p3['P1']['lo.H0']['by_n']['101']['в пределах SESOI']:.5f}".replace('.', ',')),
           ('пилот: не решено', f4(p3['pool_model']['pilot']['by_n']['101']['P1']['не решено']))]

# повторы чисел в тексте, номера прогонов, служебные числа обвязки, константы PREREG (из analysis.json и report_cvo.py)
from report_cvo import LEVEL, SESOI, COST_BAND  # noqa: E402
an = J('gha_out/cvo01_test_an/analysis.json')
run_id = lambda d: re.search(r'GITHUB_RUN_ID: (\d+)', open(P(d + '/machine.txt'), encoding='utf-8').read()).group(1)  # noqa: E731
n_hash = re.search(r'совпало \((\d+) файлов\)', open(P('gha_out/cvo01_recheck/log.txt'), encoding='utf-8').read()).group(1)
tl = open(P('gha_out/cvo01_test_an/tests.log'), encoding='utf-8').read()
n_tests, n_fail = re.search(r'проверок: (\d+)', tl).group(1), re.search(r'провалов: (\d+)', tl).group(1)
g = lambda x: f'{x:g}'.replace('.', ',')  # noqa: E731
caps = [g(p['cap_usd']) for p in v['parts']]
rid = [p['run_ids'] for p in v['parts']]
sm, n = S, v['n']
nd_ = R['П1']['only_C'] + R['П1']['only_SK']
mC, mV = mu['C_stated'], mu['C_vote']
checks += [
    ('хешей в регистрации', f"хеши {n_hash} файлов"), ('хеши совпали', f"хеши регистрации совпали ({n_hash} файла)"),
    ('max_tokens', f"max_tokens {m['max_tokens'] // 1000} {m['max_tokens'] % 1000:03d}, K = {m['k']}"),
    ('прогон волны 1', f"части 1 и 2, прогон {rid[0][0]}") if rid[0] == rid[1] else ('прогон волны 1', '<разные прогоны частей 1 и 2>'),
    ('прогон волны 2', f"части 3 и 4, прогон {rid[2][0]}") if rid[2] == rid[3] else ('прогон волны 2', '<разные прогоны частей 3 и 4>'),
    ('прогон разбора', f"прогон {run_id('gha_out/cvo01_test_an')}, коммит 199c195f"),
    ('прогон второго способа', f"прогон {run_id('gha_out/cvo01_recheck')}, коммит f6657fc9"),
    ('тесты разбора', f"проверки кода на заглушках — {n_tests}, провалов {n_fail}"), ('тесты в §7', f"{n_tests} проверки, {n_fail} провалов"),
    ('готово задач', f"Готово {v['checks']['n_done']} задача из {v['checks']['n_planned']}"),
    ('пределы частей', f"при пределах {', '.join(caps[:-1])} и {caps[-1]} $"),
    ('полоса цены', f"в полосе [{g(COST_BAND[0])}; {g(COST_BAND[1])}]") if list(COST_BAND) == c['band'] else ('полоса цены', '<полоса не та>'),
    ('§0 решено C и SK', f"у C и у SK(6) — по {f4(sm['C']['solved'])}") if sm['C']['solved'] == sm['SK']['solved'] else ('§0 решено', '<C ≠ SK>'),
    ('§0 S1', f"у одного прохода S1 — {f4(sm['S1']['solved'])}"), ('§0 S4', f"«четыре линзы» S4 — {f4(sm['S4']['solved'])}"),
    ('§0 решили', f"оба решили {round(sm['C']['solved'] * n)} задачи из {n}"),
    ('§0 ±M4 П1', f"Различие внутри ±{fmt(R['П1']['m4'][1], False, 3)} при уровне {g(LEVEL)}") if R['П1']['m4'][0] == -R['П1']['m4'][1] else ('§0 ±M4', '<M4 П1 несимметричен>'),
    ('§0 самообман', f"{f4(sm['C']['self_deception'])} у C и {f4(sm['SK']['self_deception'])} у SK"),
    ('§0 Брайеры П3', f"Брайер доли «за» на последнем голосовании ({f4(ev['C_vote']['brier'])}) ниже Брайера заявки совета ({f4(ev['C_stated']['brier'])})"),
    ('§0 E3', f"Ожидание E3 (П1 «в пределах SESOI») было {v['calibration']['E3']['expect']:.7f}".replace('.', ',') + f", исход — {v['calibration']['E3']['outcome']}"),
    ('§0 несовпавших', f"В тесте несовпавших {nd_} из {n}"),
    ('вес опоры', f"**Вес опоры:** П1 — {fmt(R['П1']['bits'], False, 2)} бит, П2 — {fmt(R['П2']['bits'], False, 2)} бит, П3 — 0 бит"),
    ('§1 SESOI П1', f"меньше {g(SESOI['P1'])}0 по модулю при M4 на уровне {g(LEVEL)}"),
    ('§1 вес П1', f"Вес — {fmt(R['П1']['bits'], False, 2)} бит: log₂"), ('§1 вес П2', f"Вес — {fmt(R['П2']['bits'], False, 2)} бит: P"),
    ('§1 N', f"при N = {n} почти недостижим"),
    ('§1 П2', f"Самообман C − SK(6): {fmt(R['П2']['point'])} {ci(*R['П2']['m4'])}"),
    ('§1 AUC: уровень', f"при {g(an['level_descr'])} на сторону — не решено"),
    ('§1 П3 не внутри ±SESOI', f"У П3 M4 {ci(*R['П3']['m4'])} не внутри ±{g(SESOI['P3'])}"),
    ('§2 SK_grf и A', f"SK_grf ({f4(sm['SK_grf']['solved'])}) выше контроля A ({f4(sm['A']['solved'])})"),
    ('§2 S4 − S1', f"S4 − S1 = {fmt(v['pairs']['S4-S1']['point'])}"), ('§2 SK − S4', f"SK − S4 = {fmt(v['pairs']['SK-S4']['point'])}"),
    ('§2 уровень разностей', f"Разности C − SK ({g(an['level_descr'])} на сторону)"),
    ('§2 AUC при неверных', f"AUC при {r3['n_wrong']} неверных из {n}"),
    ('§2 Мёрфи: фраза', f"Разрешение у заявки C не ниже, чем у доли «за» ({f4(mC['resolution'])} против {f4(mV['resolution'])}), надёжность хуже "
                       f"({f4(mC['reliability'])} против {f4(mV['reliability'])})") if mC['resolution'] >= mV['resolution'] and mC['reliability'] > mV['reliability']
    else ('§2 Мёрфи', '<знаки сравнения не те>'),
    ('§2 Мёрфи: вклад верных', f"(вклад верных в П3 — {fmt(r3['from_correct'])})"),
    ('§3 B', f"(B = {an['n_boot'] // 1000} {an['n_boot'] % 1000:03d})"),
    ('§8 траты', f"Тест — {f4(m['spent_usd'])} $ по счётчику usage"),
    ('§9 SK_grf', f"SK_grf — {f4(sm['SK_grf']['solved'])} по точке"),
]


# совет 91: потолок (§0, §1, §6), модель мощности против теста (§1), оракул и голосование (§2), Брайер E1–E10 (§5)
def sign_p2(a, b):
    """Точный двусторонний знаковый тест при p = 0,5: удвоенный хвост (у симметричного бинома то же, что сумма вероятностей
    не больше наблюдённой)."""
    k, n_ = min(a, b), a + b
    return min(1.0, 2 * sum(comb(n_, i) for i in range(k + 1)) / 2 ** n_)


nC, nSK = round(sm['C']['solved'] * n), round(sm['SK']['solved'] * n)
uC, uSK = n - nC, n - nSK
p_more, p_less = sign_p2(uSK, 0), sign_p2(uC, 0)   # наименьшее p «C больше» при доле SK и «C меньше» при доле C
lo_p, hi_p = p3['discord_bounds']
K_ = m['k']
NK, NR = round(S['oracle_K'] * n), round(S['oracle_R'] * n)
tr3 = tr['C_synth → C']
bs = [(x['expect'] - x['outcome']) ** 2 for x in v['calibration'].values()]
checks += [
    ('потолок: решено (и в §0, §6)', f"по {nC} задачи из {n}") if nC == nSK else ('потолок', '<у C и SK разное число решённых>'),
    ('потолок: строка', f"C и SK(6) решили по {nC} задачи из {n}, не решили по {uC}") if nC == nSK else ('потолок', '<у C и SK разное число решённых>'),
    ('потолок: знаковый тест', f"при {uSK} несовпавших парах, все в одну сторону, даёт p = {fmt(p_more, False)} > {g(2 * LEVEL)}"),
    ('потолок: p (и в §6)', f"p = {fmt(p_more, False)} > {g(2 * LEVEL)}"),
    ('§6 правило «C больше»', f"нужны низ M4 > 0 и знаковый тест p ≤ {g(2 * LEVEL)}"),
    ('потолок: доли', f"при доле SK {f4(sm['SK']['solved'])} вердикт «C больше» был недостижим при любом ответе C, а при доле C "
                      f"{f4(sm['C']['solved'])} «C меньше» — при любом ответе SK"),
    ('потолок: точка П1', f"не могла превысить {fmt(uSK / n)} — меньше SESOI {fmt(SESOI['P1'], False, 2)}"),
    ('потолок: запас в §6', f"запас {fmt(uSK / n)} меньше SESOI"),
    ('потолок: П2', f"не могла быть ниже {fmt(-sm['SK']['self_deception'])} (весь самообман SK) — по модулю меньше SESOI "
                    f"{fmt(SESOI['P2'], False, 2)}"),
    ('§1 тест против пилота', f"В тесте несовпавших {nd_} из {n} ({f4(nd_ / n)}) — внутри интервала бутстрепа пилота [{f4(lo_p)}; {f4(hi_p)}]"),
    ('оракул', f"хоть один из {K_} проходов SK дал верный список: {f4(S['oracle_K'])}; oracle_R — хоть одна роль в раунде 1: {f4(S['oracle_R'])}"),
    ('единогласие', f"все {K_} проходов дали ответ, и списки совпали: {f4(S['unanimous_K'])}; unanimous_R — то же у ролей в раунде 1: "
                    f"{f4(S['unanimous_R'])}"),
    ('оракул: SK', f"SK не решил по меньшей мере {NK - nSK} задач, где верный проход был ({NK} − {nSK})"),
    ('оракул: совет', f"Совет решил по меньшей мере {nC - NR} задач, где верного списка не дала ни одна роль раунда 1 ({nC} − {NR})"),
    ('синтез и итог', f"Синтез дал {d['n_synth_wrong']} неверных решений (до голосований), итог — {r3['n_wrong']}"),
    ('переписывание', f"Переписывание после голосов исправило {tr3.get('исправлен', 0)} и не испортило ни одного")
    if not tr3.get('испорчен', 0) else ('переписывание', '<испорчено не 0>'),
    ('AUC заявки C: оговорка', f"AUC заявки C ({f4(d['auc']['C_stated'])}) не независим от голосования"),
    ('Брайер E1–E10', f"{fmt(sum(bs) / len(bs), False)} (сумма {fmt(sum(bs), False)} по {len(bs)} строкам"),
]
# ссылки на строки файлов: строка отчёта засчитывается, только если цитируемые строки файла содержат названное
CV, PR = 'experiments/2026-12-09_CVO-01/cvo.py', 'experiments/2026-12-09_CVO-01/PREREG-CVO-01.md'
_lines = {}


def line(path, ln):
    if path not in _lines:
        _lines[path] = open(P(path), encoding='utf-8').read().splitlines()
    L = _lines[path]
    return L[ln - 1] if 0 < ln <= len(L) else ''


e274 = re.search(r'^## №274 .*?(?=^## №)', open(P('journal/ERRORS.md'), encoding='utf-8').read(), re.M | re.S)
pp = open(P('PREPROMPT.md'), encoding='utf-8').read()
refs = [('`cvo.py`:948–950', all(s in line(CV, 948) for s in ('dec = (', 'уверенность совета'))
         and all(s in line(CV, 950) for s in ('votes = pmap', '{dec}'))),
        ('`cvo.py`:969–971', 'vt = ' in line(CV, 969) and all(s in line(CV, 971) for s in ('call(CALLOSUM', '{vt}'))),
        ('PREREG, стр. 209–210', 'Динамика совета по шагам' in line(PR, 209)
         and all(s in line(PR, 210) for s in ('Голосование как судья', 'unanimous и oracle'))),
        ('ERRORS № 274, п. 2', bool(e274) and '2. **«Разницы нет» про интервал без вердикта.**' in e274.group(0)
         and 'имя вердикта эквивалентности' in e274.group(0)),
        ('`PREPROMPT.md` §5', 'только для вердикта эквивалентности' in pp[pp.index('## 5.'):pp.index('## 6.')])]
checks += [(f'ссылка {s}', s if ok else f'<ссылка {s} не сходится с файлом>') for s, ok in refs]
REFNUMS = {mm.group(0).strip() for s, ok in refs if ok for mm in NUM.finditer(s)}
CLASS = ('Номера строк в ссылках на `cvo.py` и PREREG и номер записи ERRORS № 274 — не данные: скрипт проверки сверяет каждую '
         'такую ссылку с текстом файла')
checks.append(('§7 ссылки — не данные', CLASS))
# §2: число описательных интервалов (все интервалы §2 и два описательных в §1) и граница ложного уровня серии (Бонферрони,
# 2 · 0,005 на интервал)
sec1 = rep[rep.index('## 1. Что значат исходы'):rep.index('## 2. Описательно')]
sec2 = rep[rep.index('## 2. Описательно'):rep.index('## 3. Второй способ')]
n2 = len(re.findall(r'\[[−+]\d,\d{4}; [−+]\d,\d{4}\]', sec2))
d1 = [s for nm, s in checks if nm in ('П2 по всем проходам', 'AUC первое − синтез')]
n1 = sum(s in sec1 for s in d1)
checks.append(('§2 интервалов и уровень серии', f"M4 при {g(an['level_descr'])} на сторону; описательных интервалов {n2 + n1} — {n2} здесь и {n1} в §1; "
                                                f"ложный уровень серии — до {fmt((n2 + n1) * 2 * an['level_descr'], False, 2)}"))
checks += [('M4 в шапке итога', f"M4 ({g(LEVEL)} на сторону)"), ('П2: нулей из N', f"разность 0 у {R['П2']['zero']} задач из {n}"),
           ('§0 строки второго способа', f"строки — во всех {rc['n_rows']} задаче")]
# §4: тексты реестра — из report_numbers.txt (печать report_cvo.py); падеж «101 задача» в отчёте исправлен руками. Приписку о
# равной цене report_cvo.py печатал сверх шаблона PREREG §5 (приписка — только при неравной цене; совет 91, п. «е»): при равной
# цене она снимается. Текст должен совпасть с записью claims.jsonl; номер утверждения — оттуда же.
rn = open(P('gha_out/cvo01_recheck/report_numbers.txt'), encoding='utf-8').read()
cl = ledger_state(ledger_load())
claim_rows = []
for k in ('П1', 'П2'):
    t = re.search(rf'^реестр {k}: (.*?)\.?$', rn, re.M).group(1).replace(f'{n} задач;', f'{n} задача;')
    if c['equal']:
        t = re.sub(r'; при равной цене \(цена C / SK\(K\) = [\d,]+\)$', '', t)
    ids = [i for i, x in cl.items() if x['text'] == t]
    cid = ids[0] if len(ids) == 1 else '<в реестре нет такого текста или он не один>'
    claim_rows.append((k, cid, cl.get(cid, {})))
    checks.append((f'§4 реестр {k}', f'«{t}»'))
    checks.append((f'§4 номер и вес {k}', f"{k} «{R[k]['verdict']}» — новое утверждение {cid}, вес {fmt(R[k]['bits'], False, 2)} бит"))

# остаток бюджета: 10 $ минус сумма столбца «Потрачено» SPEND.md (своя арифметика) — в отчёте и в последней строке SPEND.md
rows = [ln.split('|') for ln in open(os.path.join(X, 'SPEND.md'), encoding='utf-8') if ln.startswith('| `gha_par/cvo01_')]
spent = sum(float(re.match(r'\s*([\d,]+)', r[4]).group(1).replace(',', '.')) for r in rows)
left = f4(10 - spent)
checks.append(('остаток в отчёте (10 $ − сумма трат SPEND.md)', f"Остаток на CVO-01 — {left} $ из 10 $"))

# §7: итог ledger.py audit — из первой строки его журнала; каждое значение «не найдено» объяснено в §7
REF = {'180', '429', '376'}   # номера ссылок, не данные: замок ERRORS № 180, код HTTP 429, запись ERRORS № 376
led = open(os.path.join(X, 'ledger_audit_cvo.log'), encoding='utf-8').read()
lt = re.search(r'чисел: (\d+); найдено: (\d+); неинформативно \(совпадение вероятно случайно\): (\d+); не найдено: (\d+)', led)
nf = [(int(ln), x) for ln, x in re.findall(r'НЕТ\s+\S+:(\d+)\s+(.+?)\s+—', led)]
LED = r'чисел — \d+: найдено \d+, неинформативно \d+, не найдено \d+'
SELF = (r'Проверок — (\d+), расхождений — (\d+)\. Чисел от трёх цифр \(их берёт и `ledger\.py audit`\) — (\d+), '
        r'внутри проверенных строк — (\d+), вне их — (\d+): только номера ссылок')
# строки итогов §7: их числа сверяются здесь же (с журналом аудита и с итогом этого запуска), в данных их нет по построению
summary_lines = {rep[:mt.start()].count('\n') + 1 for rx in (LED, SELF) for mt in re.finditer(rx, rep)}
nf_vals = sorted({x for ln, x in nf if ln not in summary_lines})
mant = sci(la3['sign_p'], 2).split('·')[0]
explain = {n_tests: f"{n_tests} — число проверок на заглушках, строка «проверок: {n_tests}» в `gha_out/cvo01_test_an/tests.log`",
           '429': '429 — код ответа HTTP, не данные', '376': '376 — номер записи ERRORS',
           mant: f"{mant} — мантисса p = {sci(la3['sign_p'], 2)}: аудит читает число без порядка",
           left: f"{left} — остаток бюджета из `SPEND.md`, а `.md` аудит не читает",
           fmt(p_more, False): f"{fmt(p_more, False)} — наименьшее p знакового теста при {uSK} парах в одну сторону",
           f4(resid(mu['C_stated'])): f"{f4(resid(mu['C_stated']))} — остаток разложения Мёрфи заявки C"}
bm, bsum = fmt(sum(bs) / len(bs), False), fmt(sum(bs), False)
explain[bm] = explain[bsum] = f"{bm} и {bsum} — Брайер E1–E10"
# итог без двух строк итога: числа этих строк — сами итоги; с ними счёт не сходится (подстановка меняет класс своих же чисел)
cls = re.findall(r'^\s+(НЕТ|\?\?)\s+\S+?:(\d+)\s', led, re.M)
own = sum(1 for ln in summary_lines for mm in NUM.finditer(rep.splitlines()[ln - 1])
          if len(re.sub(r'\D', '', mm.group(0))) >= 3 and not re.fullmatch(r'(1[5-9]|20)\d\d', re.sub(r'\D', '', mm.group(0))))
own_nf = sum(1 for k, ln in cls if k == 'НЕТ' and int(ln) in summary_lines)
own_un = sum(1 for k, ln in cls if k == '??' and int(ln) in summary_lines)
tot, un_, nf_ = int(lt[1]) - own, int(lt[3]) - own_un, int(lt[4]) - own_nf
checks.append(('§7 итог ledger.py audit без строк итога', f"чисел — {tot}: найдено {tot - un_ - nf_}, неинформативно {un_}, не найдено {nf_}"))
checks += [(f'§7 объяснение «не найдено» {x}', explain[x]) for x in nf_vals if x in explain]


def failing(text):
    return [(nm, s) for nm, s in checks if s not in text]


bad = failing(rep)
for name, s in checks:
    print(('✓ ' if s in rep else '✗ ') + name + ': ' + s)
extra = [(f'остаток в последней строке SPEND.md = 10 $ − сумма трат ({rows[-1][5].strip()} и {left}; строк {len(rows)})', rows[-1][5].strip() == left),
         (f'все значения «не найдено» ledger.py audit объяснены в §7 ({", ".join(nf_vals)}); номера строк ссылок — классом',
          all(x in explain or x in REFNUMS for x in nf_vals))]
# совет 91: утверждения реестра, прецеденты статуса, потолок, модель мощности, оракул, Мёрфи
extra += [(f'реестр: {cid} ({k}) — статус «разницы нет», опора — отчёт', x.get('status') == 'разницы нет'
           and 'REPORT-CVO-01.md' in x.get('support', '')) for k, cid, x in claim_rows]
pm = re.search(r'Так же записаны ((?:C-\d+, )*C-\d+ и C-\d+)\.', rep)
prec = tuple(re.findall(r'C-\d+', pm.group(1))) if pm else ()
extra += [(f'прецеденты «разницы нет» в реестре: {", ".join(prec) or "<строки нет>"}',
           bool(prec) and all(cl.get(i, {}).get('status') == 'разницы нет' for i in prec)),
          (f'потолок: «C больше» и «C меньше» недостижимы (наименьшее p {fmt(p_more, False)} и {fmt(p_less, False)} > {g(2 * LEVEL)})',
           p_more > 2 * LEVEL and p_less > 2 * LEVEL),
          ('потолок: по точке разность ниже SESOI у П1 и П2', uSK / n < SESOI['P1'] and sm['SK']['self_deception'] < SESOI['P2']),
          ('доля несовпавших теста внутри интервала бутстрепа пилота', lo_p <= nd_ / n <= hi_p),
          ('оракул: нижние границы неотрицательны', NK >= nSK and nC >= NR),
          ('Мёрфи: у доли «за» равенство точное, у заявки — остаток не меньше 0,00005', abs(resid(mu['C_vote'])) < 1e-9
           and abs(resid(mu['C_stated'])) >= 5e-5)]

# покрытие: числа отчёта (те же, что берёт ledger.py audit: от трёх цифр, без годов) внутри найденных строк проверок. Строка
# итога этого скрипта в §7 считается покрытой, если она есть; её числа сверяются ниже с итогом этого же запуска.
spans = []
for _, s in checks:
    i = rep.find(s)
    while i >= 0:
        spans.append((i, i + len(s)))
        i = rep.find(s, i + 1)
ms = re.search(SELF, rep)
if ms:
    spans.append(ms.span())
nums, uncov, off = 0, [], 0
for ln, line in enumerate(rep.splitlines(True), 1):
    for mm in NUM.finditer(line.rstrip('\n')):
        raw = mm.group(0).strip()
        digits = re.sub(r'\D', '', raw)
        if len(digits) < 3 or re.fullmatch(r'(1[5-9]|20)\d\d', digits):
            continue
        nums += 1
        if not any(a <= off + mm.start() and off + mm.end() <= b for a, b in spans):
            uncov.append((ln, raw))
    off += len(line)
extra.append((f'вне проверенных строк — только номера ссылок {sorted(REF)}', all(raw in REF for _, raw in uncov)))

# отрицательный контроль: каждая подмена одного числа (последняя цифра + 1) обязана дать провал
bump = lambda s: s[:-1] + str((int(s[-1]) + 1) % 10)  # noqa: E731
subs = [('точка П3', fmt(r3['point'])), ('средняя заявка на пути «не принято»', f4(pa['не принято или сбой']['conf_mean'])),
        ('номер прогона второго способа', run_id('gha_out/cvo01_recheck')), ('наименьшее p потолка', fmt(p_more, False))]
ctrl = [(nm, len(failing(rep.replace(s, bump(s), 1))) - len(bad)) for nm, s in subs]
extra.append(('отрицательный контроль: ' + '; '.join(f'{nm} — провалов {k}' for nm, k in ctrl), all(k > 0 for _, k in ctrl)))

K = len(checks) + len(extra) + 1          # + строка итога в §7
B = len(bad) + sum(not ok for _, ok in extra)
self_line = (f"Проверок — {K}, расхождений — {B}. Чисел от трёх цифр (их берёт и `ledger.py audit`) — {nums}, "
             f"внутри проверенных строк — {nums - len(uncov)}, вне их — {len(uncov)}: только номера ссылок")
extra.append((f'строка итога в §7: {self_line}', bool(ms) and ms.group(0) == self_line))
for nm, ok in extra:
    print(('✓ ' if ok else '✗ ') + nm)
B = len(bad) + sum(not ok for _, ok in extra)
print(f'проверок: {K}; расхождений: {B}')
print(f'чисел от трёх цифр: {nums}; внутри проверенных строк: {nums - len(uncov)}; вне их: {len(uncov)}')
for ln, raw in uncov:
    print(f'  вне проверок: строка {ln}: {raw}')
sys.exit(1 if B else 0)
