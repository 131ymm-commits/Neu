#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: собирает отчёт. Все числа — из json заданий, ни одного руками; слова — из report_text.md.

  python3 make_report.py --job ../../gha_out/elephant01_analyze --power ../../gha_out/elephant01_pilot --config config_test.json \\
                         --text report_text.md --out REPORT-ELEPHANT-01.md
report_text.md — блоки, начинающиеся строкой «<!-- имя -->»; внутри — подстановки {ключ} (список ключей: --keys) и строки «@таблица имя»."""
import argparse
import json
import math
import os
import gzip
import re
import statistics as st

import elephant_world as W
from make_prereg import ARM, CELL, bits, num

HERE = os.path.dirname(os.path.abspath(__file__))
Z = 1.959963984540054
M = {'solved': 'решено', 'selfdec': 'самообман', 'over': 'завышение'}


def load(*p):
    with open(os.path.join(*p), encoding='utf-8') as f:
        return json.load(f)


def wilson(k, n):
    p, d = k / n, 1 + Z * Z / n
    m, h = (p + Z * Z / (2 * n)) / d, Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / d
    return max(0.0, m - h), min(1.0, m + h)


def span(ci, k=2):
    return f'от {num(ci[0], k)} до {num(ci[1], k)}' if ci and ci[0] is not None else '—'


def pval(p):
    return 'меньше 0,0001' if p < 1e-4 else num(p, 4)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', required=True)
    ap.add_argument('--power', required=True)
    ap.add_argument('--config', required=True)
    ap.add_argument('--text', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--posthoc', help='posthoc.json — разбор после просмотра итога')
    ap.add_argument('--keys', action='store_true')
    a = ap.parse_args()
    cfg, r, bets = load(HERE, a.config), load(a.job, 'results.json'), load(HERE, 'bets.json')
    cells = {c: r['cells'][c] for c in cfg['cells'] if c in r['cells']}                       # порядок папок и проверок — как в настройке
    tests = {q['name']: r['tests'][q['name']] for q in cfg['tests'] if q['name'] in r['tests']}
    removal = {c: r['removal'][c] for c in cells}
    alpha = cfg['alpha'] / len(cfg['tests'])
    kw, tab = {}, {}

    # подстановки: каждая ветвь, каждая проверка
    for c, x in cells.items():
        for arm, s in x.items():
            k = f"{c}_{arm.replace(':', '_')}"
            kw.update({f'n_{k}': f"{s['solved_n']} из {s['n']}", f'solved_{k}': num(s['solved']), f'conf_{k}': num(s['conf']), f'self_{k}': num(s['selfdec']),
                       f'ioi_{k}': num(s['ioi']), f'brier_{k}': num(s['brier'], 3), f'cost_{k}': num(s['cost'], 3), f'out_{k}': str(round(s['out'] / 1000)),
                       f'right_{k}': num(s['conf_right']), f'wrong_{k}': num(s['conf_wrong']), f'exact_{k}': num(s['exact'], 1),
                       f'leak_{k}': num(s['leak']['value']) if s['leak'] else '—', f'leakci_{k}': span(s['leak']['ci']) if s['leak'] else '—',
                       f'base_{k}': num(s['base'], 3), f'selfci_{k}': span(s['self_ci']), f'gap_{k}': num(s['gap'], 0), f'gaptrue_{k}': num(s['gap_true'], 0), f'corr_{k}': num(s['gap_corr']),
                       f'short_{k}': num(s['solved_short']), f'long_{k}': num(s['solved_long']), f'outmin_{k}': str(round(s['out_range'][0] / 1000)), f'outmax_{k}': str(round(s['out_range'][1] / 1000)),
                       f'over_{k}': 'завышает себя' if s['self_ci'][0] > 0 else 'недооценивает себя' if s['self_ci'][1] < 0 else 'завышения не показано'})
            if 'any_right' in s:
                kw.update({f'any_{k}': num(s['any_right']), f'copy_{k}': num(s['copies_right'])})
    for k, q in {**tests, **r['same']}.items():
        kw.update({f'd_{k}': num(q['diff']), f'ci_{k}': span(q['ci']), f'p_{k}': pval(q['p']), f'mark_{k}': q['mark'], f'ratio_{k}': num(q['cost_a'] / q['cost_b'], 1),
                   f'dearer_{k}': num(q['cost_b'] / q['cost_a'], 1), f'rbase_{k}': num(q['base_a'] / q['base_b']), f'rout_{k}': num(q['out_a'] / q['out_b'])})
        if q['measure'] == 'selfdec':
            kw.update({f'ps_{k}': num(q['part_solved']), f'pc_{k}': num(q['part_conf']), f'sa_{k}': num(q['self_a']), f'sb_{k}': num(q['self_b'])})
        if 'p_holm' in q:
            kw[f'h_{k}'] = pval(q['p_holm'])
    for k, q in r['more'].items():
        kw.update({f'm_{re.sub("[^A-Za-z0-9]+", "_", k)}': num(q['diff']), f'mci_{re.sub("[^A-Za-z0-9]+", "_", k)}': span(q['ci'])})
    for c, x in removal.items():
        for arm, s in x.items():
            k = f"{c}_{arm.replace(':', '_')}"
            kw.update({f'full_{k}': num(s['full']), f'less_{k}': num(s['without_one']), f'helped_{k}': s['helped'], f'hurt_{k}': s['hurt'], f'cases_{k}': s['cases']})
    for h, v in r['verdicts'].items():
        kw[f'v_{h}'] = v
    kw.update(cost=num(r['calls']['cost'], 2), calls=r['calls']['answers'], lines=r['calls']['lines'], failed=r['calls']['failed'],
              blocked=sum(r['calls']['blocked'].values()), gave_up=r['calls']['gave_up'], models=', '.join(r['calls']['models']), cli=', '.join(r['calls']['cli']),
              incomplete=sum(len(v) for v in r['incomplete'].values()), alpha=num(cfg['alpha']), tests=len(tests), seeds='; '.join(f"{CELL[c]} — {x['seeds']}" for c, x in cfg['cells'].items()))
    with open(os.path.join(a.job, 'recheck.txt'), encoding='utf-8') as f:
        kw['recheck'] = f.read().strip().splitlines()[-1].replace('пересчёт другим кодом: ', '')
    with open(os.path.join(a.job, 'truth.txt'), encoding='utf-8') as f:
        kw['truth'] = f.read().strip().splitlines()[-1]

    # таблицы
    main_arms = [x for x in ('one:high', 'order:medium', 'link:medium') if all(x in cells[c] for c in cells)]
    t = ['| Решено | ' + ' | '.join(CELL[c] for c in cells) + ' |', '|---|' + '---|' * len(cells)]
    for arm in main_arms:
        t.append(f'| {ARM[arm]} | ' + ' | '.join(f"{num(cells[c][arm]['solved'])} ({span(wilson(cells[c][arm]['solved_n'], cells[c][arm]['n']))})" for c in cells) + ' |')
    tab['main'] = t
    t = ['| Уверенность минус решено | ' + ' | '.join(CELL[c] for c in cells) + ' |', '|---|' + '---|' * len(cells)]
    for arm in main_arms:
        t.append(f'| {ARM[arm]} | ' + ' | '.join(num(cells[c][arm]['selfdec']) for c in cells) + ' |')
    tab['self'] = t
    t = ['| № | Предсказано | Разность (95 %) | p | p по Холму | Метка | Без одной задачи | Цена: первая / вторая, $ |', '|---|---|---|---|---|---|---|---|']
    for q in cfg['tests']:
        x = tests.get(q['name'])
        if x:
            t.append(f"| {q['name']} ({q['hyp']}) | {CELL[q['cell']]}: {ARM[q['a']]} > {ARM[q['b']]}, {M[q['measure']]} | {num(x['diff'])} ({span(x['ci'])}) | {pval(x['p'])} | "
                     f"{pval(x['p_holm'])} | **{x['mark']}** | {x['loo']['mark'] if x['loo'] else '—'} | {num(x['cost_a'], 3)} / {num(x['cost_b'], 3)} |")
    tab['tests'] = t
    t = ['| № | Разность | из неё «решено» | из неё уверенность | первая ветвь: уверенность − решено (95 %) | Брайер: первая / вторая |', '|---|---|---|---|---|---|']
    tab['parts'] = t + [f"| {k} | {num(x['diff'])} | {num(x['part_solved'])} | {num(x['part_conf'])} | {num(x['self_a'])} ({span(x['self_ci_a'])}) | {num(x['brier_a'], 3)} / {num(x['brier_b'], 3)} |"
                        for k, x in tests.items() if x['measure'] == 'selfdec']
    t = ['| Папка, ветвь | по CLI, $ | по базовой ставке, $ | выход, тыс. токенов |', '|---|---|---|---|']
    tab['price'] = t + [f"| {CELL[c]}, {ARM[arm]} | {num(cells[c][arm]['cost'], 3)} | {num(cells[c][arm]['base'], 3)} | {num(cells[c][arm]['out'] / 1000, 0)} |" for c in cells for arm in ARM if arm in cells[c]]
    t = ['| Папка, ветвь | отрыв заявленный | истинный | связь с уверенностью |', '|---|---|---|---|']
    tab['gap'] = t + [f"| {CELL[c]}, {ARM[arm]} | {num(cells[c][arm]['gap'], 0)} | {num(cells[c][arm]['gap_true'], 0)} | {num(cells[c][arm]['gap_corr'])} |" for c in cells for arm in ARM if arm in cells[c]]
    v = r['tasks']['XL']['one:high']
    tab['early'] = ['; '.join(f"{s} — {'да' if x['y'] else 'нет'}, {round(x['out'] / 1000)}" for s, x in sorted(v.items(), key=lambda kv: kv[1]['out'])) + '.']
    t = ['| Гипотеза | Вердикт |', '|---|---|']
    tab['verdicts'] = t + [f'| {h} | **{v}** |' for h, v in sorted(r['verdicts'].items(), key=lambda kv: (kv[0] == 'R', kv[0]))]
    for c, x in cells.items():
        t = [f'| {CELL[c]} папка | решено | уверенность | ИОИ | Брайер | потеря связей (95 %) | точных итогов из 6 | цена, $ | выход, тыс. токенов |', '|---|---|---|---|---|---|---|---|---|']
        for arm in (y for y in ARM if y in x):
            s = x[arm]
            t.append(f"| {ARM[arm]} | {s['solved_n']} из {s['n']} | {num(s['conf'])} | {num(s['ioi'])} | {num(s['brier'], 3)} | "
                     f"{num(s['leak']['value']) + ' (' + span(s['leak']['ci']) + ')' if s['leak'] else '—'} | {num(s['exact'], 1)} | {num(s['cost'], 3)} | {num(s['out'] / 1000, 0)} |")
        tab['cell_' + c] = t
    t = ['| Кого убрали | решено всеми | без одного | исправило | испортило |', '|---|---|---|---|---|']
    for c, x in removal.items():
        t += [f"| {ARM[arm]}, {CELL[c]} папка | {num(s['full'])} | {num(s['without_one'])} | {s['helped']} из {s['cases']} | {s['hurt']} из {s['cases']} |" for arm, s in x.items()]
    tab['removal'] = t
    power = load(a.power, 'power_least.json')['scenarios']['least']['marks']
    t = ['| № | Метка | Вес, бит |', '|---|---|---|']
    for k, x in tests.items():
        b = bits(power[k].get('А', 0), alpha)
        w = '0 (по §3 не за и не против)' if ', но ' in x['mark'] else num(b[0] if x['mark'] in ('А', 'Б') else b[1], 1) + (' (против гипотезы)' if x['mark'] == 'Б' else '')
        t.append(f"| {k} | {x['mark']} | {w} |")
    tab['weights'] = t
    t, score = ['| Ожидание до теста | Вероятность | Сбылось |', '|---|---|---|'], []
    for b in bets:
        y = bool(eval(b['cond'], {'abs': abs}, {'r': r}))                       # условия — зарегистрированный bets.json
        score.append((b['p'] - y) ** 2)
        t.append(f"| {b['text']} | {num(b['p'])} | {'да' if y else 'нет'} |")
    tab['bets'] = t
    kw.update(bets_n=len(bets), bets_yes=sum('| да |' in x for x in t), bets_brier=num(sum(score) / len(score), 3))
    if a.posthoc:
        h, lo = load(os.path.dirname(a.posthoc), os.path.basename(a.posthoc)), lambda v: f'от {num(v[0])} до {num(v[1])}'
        q = h['conf']
        t = ['| Папка | поперёк: уверенность / решено | по связям: уверенность / решено | разность уверенности (95 %) | права только группа по связям | из них увереннее та, что ошиблась |', '|---|---|---|---|---|---|']
        tab['sure'] = t + [f"| {CELL[c]} | {num(q[c]['order'])} / {num(cells[c]['order:medium']['solved'])} | {num(q[c]['link'])} / {num(cells[c]['link:medium']['solved'])} | "
                           f"{num(q[c]['diff'])} ({lo(q[c]['ci'])}) | {q[c]['only_link_right']} | {q[c]['order_surer_there']} |" for c in cells]
        kw.update(ph_only=sum(q[c]['only_link_right'] for c in cells), ph_surer=sum(q[c]['order_surer_there'] for c in cells))
        t = ['| Папка | берём ответ той группы, что увереннее | всегда группа по связям | хоть одна из двух права |', '|---|---|---|---|']
        tab['pick'] = t + [f"| {CELL[c]} | {num(x['by_conf'])} | {num(x['second'])} | {num(x['any_right'])} |" for c in cells for x in [h['pick'][f'{c}: order:medium и link:medium']]]
        x = h['pick']['XL: one:high и link:medium']
        kw.update(pick_xl=num(x['by_conf']), pick_xl_any=num(x['any_right']))
        t = ['| Ответы одной головы, очень длинная папка | задач | решила она | решила группа по связям | её выход (медиана), тыс. токенов |', '|---|---|---|---|---|']
        tab['xlparts'] = t + [f"| {k} | {x['n']} | {x['one']} | {x['link']} | {num(x['out'] / 1000, 0)} |" for k, x in h['xl'].items()]
        g, o = h['xl']['сказала, что не посчитала (уверенность не выше 0,2)'], h['xl']['остальные']
        kw.update(gave_n=g['n'], gave_link=g['link'], rest_n=o['n'], rest_one=o['one'], rest_link=o['link'], rest_p=num(o['p']))
        t = ['| Группа, короткая папка | из неверных ответов исправило (95 %) | из верных испортило (95 %) | доля решённых изменилась на (95 %) |', '|---|---|---|---|']
        tab['drop'] = t + [f"| {ARM[m]} | {num(x['fixed'])} ({lo(x['fixed_ci'])}) | {num(x['spoiled'])} ({lo(x['spoiled_ci'])}) | {num(x['net'])} ({lo(x['net_ci'])}) |" for m, x in h['removal'].items()]
        kw.update({f'{k}_{m.split(":")[0]}': x[f'{k}_cases'] for m, x in h['removal'].items() for k in ('wrong', 'right')})
        t = ['| Папка | разность уверенности | при равном заявленном отрыве (95 %) | то же, сравнение внутри полос отрыва |', '|---|---|---|---|']
        tab['equal'] = t + [f"| {CELL[c]} | {num(x['raw'])} | {num(x['at_equal'])} ({lo(x['ci'])}) | {num(x['in_bands'])} |" for c in cells for x in [h['at_equal_gap'][c]]]
        q = h['council']
        t = ['| Папка | уверенность: одна голова минус разрез поперёк (95 %) | выбор по уверенности из этих двух | всегда одна голова | разность (95 %) |', '|---|---|---|---|---|']
        tab['reverse'] = t + [f"| {CELL[c]} | {num(x['diff'])} ({lo(x['ci'])}) | {num(y['by_conf'], 3)} | {num(y['first'], 3)} | {num(y['vs_best'], 3)} (от {num(y['ci'][0], 3)} до {num(y['ci'][1], 3)}) |" for c in cells
                              for x, y in [(q[f'{c}: одна голова минус разрез поперёк, уверенность'], h['pick'][f'{c}: one:high и order:medium'])]]
        x = q['цена X5 без зёрен 2012 и 2024']
        kw.update(c_one=num(x['one'], 3), c_two=num(st.mean(x['these_two'])), c_ratio=num(x['base_ratio']), seeds_n=q['разных зёрен там, где права только группа по связям']['seeds_n'], pw05=num(q['X5 на уровне 0,05']['power']), bits05=num(q['X5 на уровне 0,05']['bits'], 1))
        for m in ('order', 'link'):
            x = q[f'председатель без одной записки, {m}:medium']
            kw.update({f'less_conf_{m}': num(x['conf_less']), f'fall_{m}': num(-x['change']), f'fallci_{m}': f"от {num(-x['change_ci'][1])} до {num(-x['change_ci'][0])}"})
        kw.update({f'surer_{c}': f"{h['conf'][c]['order_surer_there']} из {h['conf'][c]['only_link_right']}" for c in cells})
        s = h['signs']['S: order:medium']
        kw.update(gapr_s=num(s['gap_right'], 0), gapw_s=num(s['gap_wrong'], 0))
        s = h['signs']['XL: link:medium']
        kw.update(gapr_xl=num(s['gap_right'], 0), gapw_xl=num(s['gap_wrong'], 0), gapn_xl=s['wrong'])
        s = h['signs']['XL: one:high']
        kw.update(auc_xl=num(s['conf']), auc_xl_ci=lo(s['conf_ci']), auc_ord_s=num(h['signs']['S: order:medium']['conf']), auc_ord_l=num(h['signs']['L: order:medium']['conf']), auc_ord_xl=num(h['signs']['XL: order:medium']['conf']))
        # X5, если бы два ответа, прерванные на пределе длины, оказались верными
        import elephant_analyze as A
        one, link = ({s: v['y'] for s, v in r['tasks']['XL'][m].items()} for m in ('one:high', 'link:medium'))
        kw['p_one_lost'] = num(A.mcnemar(sum(link[s] > (one[s] or s == '2012') for s in one), sum(link[s] < (one[s] or s == '2012') for s in one)), 3)
        kw['p_two_long'] = num(A.mcnemar(sum(link[s] > (one[s] or s in ('2012', '2024')) for s in one), sum(link[s] < (one[s] or s in ('2012', '2024')) for s in one)), 3)
        kw.update(only_link=sum(link[s] > one[s] for s in one), only_one=sum(link[s] < one[s] for s in one), loo_p=num(tests['X5']['loo']['p'], 3))
    if a.keys:
        print(json.dumps(kw, ensure_ascii=False, indent=0))
        return
    with open(os.path.join(HERE, a.text), encoding='utf-8') as f:
        text = re.sub(r'^<!-- .*? -->\n', '', f.read(), flags=re.M)
    out = []
    for line in text.splitlines():
        m = re.fullmatch(r'@таблица (\w+)', line.strip())
        if m:
            out += tab[m.group(1)]
            continue
        for k in re.findall(r'\{([A-Za-z0-9_=]+)\}', line):
            line = line.replace('{' + k + '}', str(kw[k]))
        out.append(line)
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out).rstrip() + '\n')
    # неокруглённые числа отчёта одним файлом рядом с ним: по нему сверяется ledger.py (сами json лежат в gha_out/)
    slim = lambda d: {k: v for k, v in d.items() if k not in ('eg', 'gg')}
    calc = dict(wilson={c: {m: wilson(cells[c][m]['solved_n'], cells[c][m]['n']) for m in main_arms} for c in cells},
                out_thousands={c: {m: s['out'] / 1000 for m, s in x.items()} for c, x in cells.items()},
                ratios={k: dict(cost=q['cost_a'] / q['cost_b'], cost_inverse=q['cost_b'] / q['cost_a'], base=q['base_a'] / q['base_b'], out=q['out_a'] / q['out_b']) for k, q in tests.items()},
                weights={k: bits(power[k].get('А', 0), alpha) for k in tests}, bets_brier=sum(score) / len(score))
    # счёт сверок — из текста раннера; длина двух оборванных ответов (§4) — из сырого вывода
    calc['checks'] = {n: [int(x) for x in re.findall(r'\d+', open(os.path.join(a.job, n + '.txt'), encoding='utf-8').read())] for n in ('recheck', 'truth')}
    with gzip.open(os.path.join(HERE, 'test', 'calls.jsonl.gz'), 'rt', encoding='utf-8') as f:
        calc['two_turns_out_thousands'] = {x['key']: x['out'] / 1000 for x in map(json.loads, f) if (x['turns'] or 0) > 1 and '|one:high|' in x['key']}
    if a.posthoc:
        calc['p'] = {k: float(kw[k].replace(',', '.')) for k in ('p_one_lost', 'p_two_long')}
    with open(os.path.join(HERE, 'report_numbers.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(note='Собрано make_report.py из json раннера; источники — ' + ', '.join(x for x in (a.job, a.posthoc) if x), cells={c: {m: slim(s) for m, s in x.items()} for c, x in cells.items()},
                       tests=tests, same=r['same'], removal=removal, calls=r['calls'], posthoc=load(os.path.dirname(a.posthoc), os.path.basename(a.posthoc)) if a.posthoc else None, computed=calc), f, ensure_ascii=False, indent=1)
    print('записано', a.out, 'строк', len(out))


if __name__ == '__main__':
    main()
