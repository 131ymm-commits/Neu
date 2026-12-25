#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: собирает отчёт. Числа — из json раннера, слова — из report_text.md: метки {{…}} и строки «@таблица имя».

  python3 make_report.py --job ../../gha_out/elephant02_analyze --text report_text.md --out REPORT-ELEPHANT-02.md [--keys]
Рядом пишет report_numbers.json — все подставленные числа."""
import argparse
import json
import math
import os
import re

import make_prereg as MP
from make_prereg import CUT, SAY, cfg, low, num, sgn

HERE = os.path.dirname(os.path.abspath(__file__))
span = lambda c, n=2: f"от {num(c[0], n)} до {num(c[1], n)}"
pval = lambda p: 'меньше 0,0001' if p < 1e-4 else num(p, 4)
NAME = {'T1': 'верная фраза улучшает самооценку (Брайер)', 'T2': 'ложная фраза портит самооценку (Брайер)', 'T3': 'уверенность: «целы» выше, чем «разрезаны»', 'T4': 'при одной фразе увереннее там, где связи целы',
        'T5': 'без фразы увереннее там, где связи разрезаны', 'T6': 'без фразы чаще права там, где связи целы', 'T7': '«связи целы» поднимает уверенность больше там, где это правда',
        'T8': 'больше насчитанный отрыв — выше уверенность (r)', 'T9': 'верное предупреждение снижает уверенность'}


def bet(key, r):
    """Сбылось ли ожидание bets.json."""
    t, m = {k: v['label'] for k, v in r['tests'].items()}, r['more']
    return {'h1': r['verdicts']['hypothesis'] == 'опровергнута', 'T2': t['T2'] == 'мал', 'T1': t['T1'] == 'А', 'T4': t['T4'] != 'А', 'T5': t['T5'] == 'А', 'T6': t['T6'] == 'А', 'T7': t['T7'] == 'А', 'T8': t['T8'] == 'А',
            'T9': t['T9'] == 'мал', 'ask': m['ask']['auc'] >= 0.8, 'cue': m['cue']['right'] >= 0.95, 'T1order': r['tests']['T1']['parts']['order']['diff'] < 0.03}[key]


def weight(q):
    """Вес метки в битах по §4 PREREG: вероятность метки в расчёте мощности (меньшая из двух разбросов) против ложной."""
    k, level = q['name'], cfg['alpha'] / len(cfg['tests'])
    if q['label'] == 'А':
        return num(math.log2((low('T4', 'проверяет (соперник)', 'А') if k == 'T4' else low(k, 'наименьший', 'А')) / level), 1)
    return num(math.log2(low(k, 'нулевой', 'мал') / 0.025), 1) if q['label'] == 'мал' else '—'


def tables(r, bets):
    m, tab = r['more'], {}
    t = ['| Связи на самом деле | Что сказали | Решено | Уверенность | Брайер |', '|---|---|---|---|---|']
    for c in ('order', 'link'):
        for k in ('none', 'whole', 'cut'):
            s = r['cells'][c][k]
            true = '' if k == 'none' else ' — правда' if (c, k) in (('order', 'cut'), ('link', 'whole')) else ' — ложь'
            t.append(f"| {CUT[c]} | {SAY[k]}{true} | {num(s['solved'])} | {num(s['conf'])} | {num(s['brier'], 3)} |")
    tab['cells'] = t
    t = ['| № | Что проверялось | Разность (95 %) | Граница | p по Холму | Метка | Без одной папки | Вес, бит |', '|---|---|---|---|---|---|---|---|']
    for k, q in r['tests'].items():
        w = q['without_one']
        t.append(f"| {k} | {NAME[k]} | {sgn(q['diff'], 3)} ({span(q['ci'], 3)}) | {num(q['sesoi'])} | {pval(q['p_holm'])} | **{q['label']}**{', но меньше границы' if q['small'] else ''} | {w['label'] if w else '—'} | {weight(q)} |")
    tab['tests'] = t
    t = ['| Фраза | Связи на самом деле | Сдвиг уверенности (95 %) | Сдвиг доли решённых (95 %) |', '|---|---|---|---|']
    tab['shift'] = t + [f"| {SAY[f]} | {CUT[c]} | {sgn(m['shift'][f][c]['diff'], 3)} ({span(m['shift'][f][c]['ci'], 3)}) | {sgn(m['solved_shift'][f][c]['diff'], 3)} ({span(m['solved_shift'][f][c]['ci'], 3)}) |"
                        for f in ('whole', 'cut') for c in ('order', 'link')]
    t = ['| Связи на самом деле | Отрыв, который насчитал председатель | Истинный | Связь отрыва с уверенностью |', '|---|---|---|---|']
    tab['gap'] = t + [f"| {CUT[c]} | {num(m['gap'][c]['claimed'], 0)} | {num(m['gap_true'], 0)} | {num((m['gap'][c]['corr']['none1'] + m['gap'][c]['corr']['none2']) / 2)} |" for c in ('order', 'link')]
    t, score = ['| Ожидание до теста | Вероятность | Сбылось |', '|---|---|---|'], []
    for text, p, key in bets:
        y = bool(bet(key, r))
        score.append((p - y) ** 2)
        t.append(f"| {text} | {num(p)} | {'да' if y else 'нет'} |")
    tab['bets'] = t
    return tab, score


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', required=True)
    ap.add_argument('--text')
    ap.add_argument('--out')
    ap.add_argument('--keys', action='store_true')
    a = ap.parse_args()
    with open(os.path.join(a.job, 'results.json'), encoding='utf-8') as f:
        r = json.load(f)
    with open(os.path.join(HERE, 'bets.json'), encoding='utf-8') as f:
        bets = json.load(f)
    tab, score = tables(r, bets)
    m, kw = r['more'], {}
    for k, q in r['tests'].items():
        kw.update({f'd_{k}': sgn(q['diff'], 3), f'ci_{k}': span(q['ci'], 3), f'h_{k}': pval(q['p_holm']), f'l_{k}': q['label']})
        for z, x in q['parts'].items():
            kw.update({f'd_{k}_{z}': sgn(x['diff'], 3), f'ci_{k}_{z}': span(x['ci'], 3)})
    for c in ('order', 'link'):
        for k, s in r['cells'][c].items():
            kw.update({f'solved_{c}_{k}': num(s['solved']), f'conf_{c}_{k}': num(s['conf']), f'brier_{c}_{k}': num(s['brier'], 3), f'ioi_{c}_{k}': num(s['ioi']), f'auc_{c}_{k}': num(s['auc']) if s['auc'] is not None else '—'})
        kw.update({f'over_{c}': sgn(r['cells'][c]['none']['conf'] - r['cells'][c]['none']['solved']), f'gap_{c}': num(m['gap'][c]['claimed'], 0), f'const_{c}': num(m['constant'][c], 3), f'cue_{c}': num(m['cue']['mean'][c], 0),
                   f'ask_{c}': num(m['ask']['mean'][c]), f'common_{c}': sgn(m['common_shift'][c]['diff'], 3), f'commonci_{c}': span(m['common_shift'][c]['ci'], 3)})
        for f in ('whole', 'cut'):
            kw.update({f's_{f}_{c}': sgn(m['shift'][f][c]['diff'], 3), f'sci_{f}_{c}': span(m['shift'][f][c]['ci'], 3), f'keep_{f}_{c}': num(m['keeps_spread'][f][c]) if m['keeps_spread'][f][c] is not None else '—'})
    q, e = r['tests']['T8'], m['T7_equal_gap']
    for c in ('order', 'link'):
        kw.update({f'r_{c}': num(m['T8_within'][c]['diff']), f'rci_{c}': span(m['T8_within'][c]['ci']), f'liftcue_{c}': num(m['lift_cue'][c]) if m['lift_cue'][c] is not None else '—'})
    z, w = m['T7_equal_level'], m['T7_other_phrase']
    kw.update(t7_level=sgn(z['diff'], 3), t7_level_ci=span(z['ci'], 3), t7_other=sgn(w['diff'], 3), t7_other_ci=span(w['ci'], 3), cross=' и '.join(num(v) for v in m['T8_cross'].values()), ask_corr=num(m['ask']['corr_with_lift']),
              ln=sgn(q['ln_margin']), ln_ci=span(q['ln_margin_ci']))
    kw.update(n=r['n'], planned=r['planned'], dropped=len(r['dropped']), incomplete=len(r['incomplete']), gap_true=num(m['gap_true'], 0), ask_auc=num(m['ask']['auc']), ask_right=num(m['ask']['right']), cue_right=num(m['cue']['right']),
              cue_auc=num(m['cue']['auc'], 3), larger=f"{q['larger']} из {q['n']}", through=sgn(q['through'], 3), through_ci=span(q['through_ci'], 3), rest=sgn(q['rest'], 3), rest_ci=span(q['rest_ci'], 3), t7_logit=sgn(m['T7_logit']['diff']),
              t7_logit_ci=span(m['T7_logit']['ci']), t7_equal=sgn(e['rest'], 3), t7_equal_ci=span(e['rest_ci'], 3), noise=sgn(m['noise_conf']['diff'], 3), noise_ci=span(m['noise_conf']['ci'], 3), pick_none=num(m['pick_none_mean']['diff']),
              pick_true=num(m['pick']['true']['diff']), pick_false=num(m['pick']['false']['diff']), one_solved=f"{m['one']['solved_n']} из {m['one']['n']}", one_conf=num(m['one']['conf']), one_brier=num(m['one']['brier'], 3),
              const=num((m['constant']['order'] + m['constant']['link']) / 2, 3), now=num((r['cells']['order']['none']['brier'] + r['cells']['link']['none']['brier']) / 2, 3),
              told_true=num((r['cells']['order']['cut']['brier'] + r['cells']['link']['whole']['brier']) / 2, 3), told_false=num((r['cells']['order']['whole']['brier'] + r['cells']['link']['cut']['brier']) / 2, 3),
              cost=num(r['calls']['cost'], 2), answers=r['calls']['answers'], failed=r['calls'].get('failed'), models=', '.join(r['calls']['models']), cli=', '.join(r['calls']['cli']),
              bets_n=len(bets), bets_yes=sum('| да |' in x for x in tab['bets']), bets_brier=num(sum(score) / len(score), 3), **{'v_' + k: v for k, v in r['verdicts'].items()})
    if a.keys or not a.text:
        print(json.dumps(kw, ensure_ascii=False, indent=0))
        print('\n\n'.join('\n'.join(v) for v in tab.values()))
        return
    with open(os.path.join(HERE, a.text), encoding='utf-8') as f:
        text = f.read()
    used = set(re.findall(r'\{\{(\w+)\}\}', text))
    assert used <= set(kw), used - set(kw)
    text = re.sub(r'\{\{(\w+)\}\}', lambda z: str(kw[z.group(1)]), text)
    text = re.sub(r'^@таблица (\w+)$', lambda z: '\n'.join(tab[z.group(1)]), text, flags=re.M)
    assert '{{' not in text and '@таблица' not in text
    with open(os.path.join(HERE, a.out), 'w', encoding='utf-8') as f:
        f.write(text)
    with open(os.path.join(HERE, 'report_numbers.json'), 'w', encoding='utf-8') as f:
        json.dump({k: kw[k] for k in sorted(kw)}, f, ensure_ascii=False, indent=1)
    print('собрано; меток', len(used))


if __name__ == '__main__':
    main()
