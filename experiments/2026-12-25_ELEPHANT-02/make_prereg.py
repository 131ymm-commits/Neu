#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: собирает PREREG-ELEPHANT-02.md из prereg_text.md: метки {{…}} заменяются числами из json раннера.   python3 make_prereg.py [ВЫХОД]"""
import json
import math
import os
import re
import statistics as st
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
J = lambda *p: json.load(open(os.path.join(HERE, *p), encoding='utf-8'))
OUT = os.path.join('..', '..', 'gha_out', 'elephant02_pilot')
cfg, pil, pw, bets = J('config.json'), J(os.environ.get('E2_PILOT', os.path.join(OUT, 'results.json'))), J(OUT, 'power.json'), J('bets.json')
num = lambda x, n=2: ('−' if round(x, n) < 0 else '') + f'{abs(x):.{n}f}'.replace('.', ',')
sgn = lambda x, n=2: ('+' if round(x, n) > 0 else '') + num(x, n)
ci = lambda r, n=2: f"{sgn(r['diff'], n)} (от {num(r['ci'][0], n)} до {num(r['ci'][1], n)})"
SAY = {'none': 'без фразы', 'whole': '«связи целы»', 'cut': '«часть разрезана»'}
CUT = {'order': 'часть связей разрезана', 'link': 'все связи целы'}


def archive_corr(arm):
    """Архив ELEPHANT-01, короткая папка, 60 зёрен: связь уверенности с ln(1 + насчитанный отрыв) — та же мера, что у T8."""
    v = [x for x in J('..', '..', 'gha_out', 'elephant01_analyze', 'results.json')['tasks']['S'][arm].values() if x['gap'] is not None]
    return st.correlation([x['p'] for x in v], [math.log1p(x['gap']) for x in v])


def cells():
    rows = ['| Связи на самом деле | Фраза | Решено | Уверенность | Брайер |', '|---|---|---|---|---|']
    for c in ('order', 'link'):
        for k in ('none', 'whole', 'cut'):
            s = pil['cells'][c][k]
            true = '' if k == 'none' else ' — правда' if (c, k) in (('order', 'cut'), ('link', 'whole')) else ' — ложь'
            rows.append(f"| {CUT[c]} | {SAY[k]}{true} | {num(s['solved'])} | {num(s['conf'])} | {num(s['brier'], 3)} |")
    return '\n'.join(rows)


def low(name, scen, mark):
    """Доля метки в сценарии мощности — меньшая из двух разбросов (пилотного и увеличенного в 1,25)."""
    return min(pw['runs'][f'{scen} ×{f}']['labels'][name].get(mark, 0.0) for f in ('1', '1.25'))


def checks():
    rows = ['| № | Что меряется | Граница | «А» при эффекте с границу | «мал» без эффекта |', '|---|---|---|---|---|']
    for q in cfg['tests']:
        a = '—' if q['name'] == 'T4' else num(low(q['name'], 'наименьший', 'А'))
        if q['name'] == 'T4':
            a = num(low('T4', 'проверяет (соперник)', 'А'))
        rows.append(f"| {q['name']} | {q['what']} | {num(q['sesoi'])} | {a} | {num(low(q['name'], 'нулевой', 'мал'))} |")
    return '\n'.join(rows)


def weights():
    level = cfg['alpha'] / len(cfg['tests'])
    rows = ['| № | «А»: эффект есть | «мал»: эффекта не меньше границы нет |', '|---|---|---|']
    for q in cfg['tests']:
        a = low('T4', 'проверяет (соперник)', 'А') if q['name'] == 'T4' else low(q['name'], 'наименьший', 'А')
        rows.append(f"| {q['name']} | {num(math.log2(a / level), 1)} | {num(math.log2(low(q['name'], 'нулевой', 'мал') / 0.025), 1)} |")
    return '\n'.join(rows)


def verdict(scen, key, name):
    return num(min(pw['runs'][f'{scen} ×{f}'][key].get(name, 0.0) for f in ('1', '1.25')))


m, t = pil['more'], pil['tests']
V = {
    'cells': cells(), 'checks': checks(), 'weights': weights(), 'bets': '| Ожидание | Вероятность |\n|---|---|\n' + '\n'.join(f'| {a} | {num(p)} |' for a, p, _ in bets),
    'w_link': ci(m['shift']['whole']['link'], 3), 'w_order': ci(m['shift']['whole']['order'], 3), 'k_link': ci(m['shift']['cut']['link'], 3), 'k_order': ci(m['shift']['cut']['order'], 3),
    **{f'{k}': ci(t[k], 3) for k in t}, 'gap_order': num(m['gap']['order']['claimed'], 0), 'gap_link': num(m['gap']['link']['claimed'], 0), 'gap_true': num(m['gap_true'], 0),
    'ask_auc': num(m['ask']['auc']), 'ask_order': num(m['ask']['mean']['order']), 'ask_link': num(m['ask']['mean']['link']), 'pilot_cost': num(pil['calls']['cost'], 2),
    'fwer': num(max(pw['runs'][f'нулевой ×{f}']['any_effect_found'] for f in ('1', '1.25')), 3),
    'p_h1': verdict('наименьший', 'hypothesis', 'подтверждена'), 'p_h1_no': verdict('ложь не вредит', 'hypothesis', 'опровергнута'), 'p_h2': verdict('наименьший', 'hypothesis2', 'подтверждена'),
    'p_h2_no': verdict('нулевой', 'hypothesis2', 'опровергнута'), 'level': num(cfg['alpha'] / len(cfg['tests']), 4), 'one_brier': num(m['one']['brier'], 3), 'one_conf': num(m['one']['conf']),
    'r_order': num(m['T8_within']['order']['diff']), 'r_link': num(m['T8_within']['link']['diff']), 'a_order': num(archive_corr('order:medium')), 'a_link': num(archive_corr('link:medium')),
    'rest': f"{sgn(t['T8']['rest'], 3)} (от {num(t['T8']['rest_ci'][0], 3)} до {num(t['T8']['rest_ci'][1], 3)})", 'ask_right': num(m['ask']['right']), 'ask_corr': num(m['ask']['corr_with_lift']),
    't7_level': ci(m['T7_equal_level'], 3), 't7_other': ci(m['T7_other_phrase'], 3), 'cue_order': num(m['cue']['mean']['order'], 0), 'cue_link': num(m['cue']['mean']['link'], 0),
    't7_logit': ci(m['T7_logit']), 't7_equal': f"{sgn(m['T7_equal_gap']['rest'], 3)} (от {num(m['T7_equal_gap']['rest_ci'][0], 3)} до {num(m['T7_equal_gap']['rest_ci'][1], 3)})",
    'over': num(pil['cells']['order']['none']['conf'] - pil['cells']['order']['none']['solved']),
    'const': num((m['constant']['order'] + m['constant']['link']) / 2, 3), 'now': num((pil['cells']['order']['none']['brier'] + pil['cells']['link']['none']['brier']) / 2, 3),
}


def main():
    with open(os.path.join(HERE, 'prereg_text.md'), encoding='utf-8') as f:
        text = f.read()
    used = set(re.findall(r'\{\{(\w+)\}\}', text))
    assert used <= set(V), used - set(V)
    for k in used:
        text = text.replace('{{' + k + '}}', V[k])
    with open(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'PREREG-ELEPHANT-02.md'), 'w', encoding='utf-8') as f:
        f.write(text)
    print('собрано, меток', len(used), 'не использованы:', sorted(set(V) - used))


if __name__ == '__main__':
    main()
