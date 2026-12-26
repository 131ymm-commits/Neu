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


def bet(cond, r):
    """Сбылось ли ожидание: условие — выражение из зарегистрированного bets.json; t — метки проверок, v — вердикты, m — описательные числа."""
    return bool(eval(cond, {'__builtins__': {}}, dict(r=r, m=r['more'], v=r['verdicts'], t={k: x['label'] for k, x in r['tests'].items()})))


def odds(q):
    """(вероятность метки, если утверждение верно; вероятность, если неверно) — §4 PREREG: расчёт мощности, меньшая из двух разбросов. У «Б» и «не решено» веса нет."""
    k = q['name']
    if q['label'] == 'А':
        return (low('T4', 'проверяет (соперник)', 'А') if k == 'T4' else low(k, 'наименьший', 'А')), cfg['alpha'] / len(cfg['tests'])
    return (low(k, 'нулевой', 'мал'), 0.025) if q['label'] == 'мал' else None


def weight(q):
    """Вес метки в битах."""
    return num(math.log2(odds(q)[0] / odds(q)[1]), 1) if odds(q) else '—'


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
    t7, lv, eq, ot, lo = r['tests']['T7'], m['T7_equal_level'], m['T7_equal_gap'], m['T7_other_phrase'], m['T7_logit']
    tab['t7'] = ['| Простое объяснение T7 | Разность с поправкой (95 %) | Снимает ли T7 |', '|---|---|---|', f"| без поправок | {sgn(t7['diff'], 3)} ({span(t7['ci'], 3)}) | — |",
                 f"| у группы с разрезанными связями уверенность и так выше, поднимать меньше | {sgn(lv['diff'], 3)} ({span(lv['ci'], 3)}) | частично |", f"| при большом отрыве поднимать некуда | {sgn(eq['rest'], 3)} ({span(eq['rest_ci'], 3)}) | нет |",
                 f"| дело в шкале: разность в логитах | {sgn(lo['diff'])} ({span(lo['ci'])}) | нет |", f"| так действует любая фраза: та же разность для «часть разрезана» | {sgn(ot['diff'], 3)} ({span(ot['ci'], 3)}) | нет |"]
    t, score = ['| Ожидание до теста | Вероятность | Сбылось |', '|---|---|---|'], []
    for text, p, cond in bets:
        y = bet(cond, r)
        score.append((p - y) ** 2)
        t.append(f"| {text} | {num(p)} | {'да' if y else 'нет'} |")
    tab['bets'] = t
    return tab, score


def posthoc(root, tab, r):
    """Числа трёх разборов после теста (раннер): posthoc — код записан до анализа; posthoc2 и posthoc3 — вопросы придуманы после просмотра итога."""
    d = {}
    for k in ('posthoc', 'posthoc2', 'posthoc3'):
        with open(os.path.join(root, 'elephant02_' + k, k + '.json'), encoding='utf-8') as f:
            d[k] = json.load(f)
    p, q, z = d['posthoc'], d['posthoc2'], d['posthoc3']
    kw = dict(code_right=num(p['code_right']), code=num(p['без фразы']['code'], 3), code_gain=sgn(p['без фразы']['gain']['diff'], 3), code_gain_ci=span(p['без фразы']['gain']['ci'], 3),
              code_told=num(p['с верной фразой']['code'], 3), code_told_gain=sgn(p['с верной фразой']['gain']['diff'], 3), code_told_gain_ci=span(p['с верной фразой']['gain']['ci'], 3),
              share=num(q['share']['share']), share_ci=span(q['share']['ci']), restored='те же' if q['restored']['same_labels'] else 'ДРУГИЕ', names_true=q['names_split']['link']['whole'], names_false=q['names_split']['order']['whole'],
              against_false=len(q['disputes_split']['order']['whole']), against_true=len(q['disputes_split']['link']['whole']), n_all=q['restored']['n'])
    for k, name in (('always', 'всегда целы против верная'), ('always_none', 'всегда целы против без фразы')):
        kw.update({k: sgn(z['always'][name]['diff'], 3), k + '_ci': span(z['always'][name]['ci'], 3)})
    b = z['believer']
    kw.update(b_shift=num(b['shift'], 3), b_one=num(b['T2_if_whole_believed'], 3), b_both=num(b['T2_if_both_believed'], 3), always_brier=num(z['brier']['всегда целы'], 3), b_edge=num(b['T2_ci'][1], 3))
    t2 = r['tests']['T2']
    half, se = (t2['ci'][1] - t2['ci'][0]) / 2, t2['sd'] / math.sqrt(t2['n'])
    kw.update(b_prob=num(0.5 * (1 + math.erf((t2['sesoi'] - half - b['T2_if_whole_believed']) / se / math.sqrt(2)))))       # вероятность метки «мал», если истинная T2 — как у слепой веры одной фразе (нормальное приближение)
    t = ['| Что сказали обеим группам | Решено, если брать более уверенную | Решено, если бросать монету | Разность (95 %) | Права только группа с целыми связями — увереннее другая |', '|---|---|---|---|---|']
    for k, name, s in (('без фразы', 'ничего', 'none'), ('верная', 'правду', 'true'), ('ложная', 'неправду', 'false')):
        v, w = z['pick'][k], z['rivals'][k]['права только с целыми']
        kw.update({f'coin_{s}': num(v['coin']), f'pd_{s}': sgn(v['diff']['diff'], 3), f'pdci_{s}': span(v['diff']['ci'], 3), f'rival_{s}': f"{w['wrong_surer']} из {w['n']}"})
        t.append(f"| {name} | {num(v['solved'])} | {num(v['coin'])} | {sgn(v['diff']['diff'], 3)} ({span(v['diff']['ci'], 3)}) | {w['wrong_surer']} из {w['n']} |")
    tab['pick'] = t
    v = z['auc']['order, без фразы']
    kw.update(auc_o=num(v['auc']), auc_o_ci=span(v['ci']), t1_a=num(z['each']['none1']['T1']['diff'], 3), t1_b=num(z['each']['none2']['T1']['diff'], 3), t2_a=sgn(z['each']['none1']['T2']['diff'], 3), t2_b=sgn(z['each']['none2']['T2']['diff'], 3),
              same_prompts=z['same_prompts'], named_n=z['named']['yes']['n'], unnamed_n=z['named']['no']['n'], named=sgn(z['named']['yes']['diff'], 3), unnamed=sgn(z['named']['no']['diff'], 3), named_diff=sgn(z['named']['diff'], 3), named_ci=span(z['named']['ci'], 3))
    for c in ('order', 'link'):
        for k, s in (('без фразы', 'none'), ('верная', 'true')):
            kw.update({f'ov_{c}_{s}': sgn(z['over'][c][k]['diff']), f'ovci_{c}_{s}': span(z['over'][c][k]['ci'])})
    return kw


def sizes():
    """Длина папки в тыс. токенов — вход одной головы в ELEPHANT-01; у самой длинной без двух дважды посчитанных оборванных ответов, как в том отчёте."""
    with open(os.path.join(HERE, '..', '2026-12-25_ELEPHANT-01', 'report_numbers.json'), encoding='utf-8') as f:
        d = json.load(f)
    return dict(S=d['cells']['S']['one:high']['inp'] / 1000, L=d['cells']['L']['one:high']['inp'] / 1000, XL=d['posthoc']['council']['цена X5 без зёрен 2012 и 2024']['input_rest'] / 1000)


def council(root, tab):
    """Числа, появившиеся после совета 100: posthoc4 — проверка его замечаний одним кодом; posthoc5 — уверенность по ответу на прямой вопрос; archive — закрывающая
    проверка по правилу ARCHIVE-CHECK.md."""
    with open(os.path.join(root, 'elephant02_posthoc4', 'posthoc4.json'), encoding='utf-8') as f:
        d = json.load(f)
    with open(os.path.join(root, 'elephant02_archive', 'archive.json'), encoding='utf-8') as f:
        w = json.load(f)
    with open(os.path.join(root, 'elephant02_posthoc5', 'posthoc5.json'), encoding='utf-8') as f:
        v = json.load(f)
    a, b = d['const']['без фразы'], d['const']['с верной фразой']
    kw = dict(one=num(d['one'], 3), one_b=num(a['one'], 3), one_told=num(b['one'], 3), now_one=num(a['own_minus_one']['diff'], 3), told_one=num(b['own_minus_one']['diff'], 3), told_one_ci=span(b['own_minus_one']['ci'], 3),
              one_code=num(a['one_minus_code']['diff'], 3), one_code_ci=span(a['one_minus_code']['ci'], 3), one_share=num(a['share_of_code_gain']), add_shift=num(d['add']['shift'], 3), add_b=num(d['add']['plus'], 3), add_told=num(d['add']['told'], 3),
              half_want=num(d['half']['believed'], 3), half_seen=sgn(d['half']['seen']['diff'], 3), half_ci=span(d['half']['seen']['ci'], 3), half_diff=num(d['half']['diff']['diff'], 3), half_diff_ci=span(d['half']['diff']['ci'], 3))
    for k in ('pooled', 'order', 'link', 'own'):
        kw.update({f'lv_{k}': num(d['level']['at_' + k]['diff'], 3), f'lvci_{k}': span(d['level']['at_' + k]['ci'], 3)})
    kw.update(tw_order=num(d['level']['twins']['order']), tw_link=num(d['level']['twins']['link']), qu_b=num(v['brier']['ask'], 3), qu_thr=num(v['pilot']['threshold'], 3), qu_pilot=num(v['pilot']['right']), qu_order=num(v['known']['order']),
              qu_link=num(v['known']['link']), qu_one=num(v['one_minus_ask']['diff'], 3), qu_one_ci=span(v['one_minus_ask']['ci'], 3))
    x = d['level']['at_pooled']
    at = next(i for i, s in enumerate(tab['t7']) if 'и так выше' in s)
    tab['t7'].insert(at + 1, f"| то же, с поправкой ещё и на шум исходного уровня (разбор после теста) | {sgn(x['diff'], 3)} ({span(x['ci'], 3)}) | не исключено |")
    t = ['| Папка, тыс. токенов | Одно число | Код | Председатель | Одно число − код (95 %) | Узнано разрезов: разрезаны / целы | Слов if и unless: разрезаны / целы |', '|---|---|---|---|---|---|---|']
    for k, size in sizes().items():
        size = num(size, 0) + (', здесь выбран порог' if k == 'S' else '')
        x = w[k]
        z, n, u = x['one_minus_code'], x['known'], x['cue']
        t.append(f"| {size} | {num(x['brier']['one'], 3)} | {num(x['brier']['code'], 3)} | {num(x['brier']['chair'], 3)} | {sgn(z['diff'], 3)} ({span(z['ci'], 3)}) | {num(n['order'])} / {num(n['link'])} | {num(u['order']['mean'], 0)} / {num(u['link']['mean'], 0)} |")
        kw.update({f'ar_{k}': sgn(z['diff'], 3), f'arci_{k}': span(z['ci'], 3), f'ark_{k}_order': num(n['order']), f'ark_{k}_link': num(n['link']), f'arauc_{k}': num(x['auc'], 3),
                   **{f'arw_{k}_{c}': f"{num(u[c]['mean'], 0)} (от {u[c]['low']} до {u[c]['high']})" for c in u}, **{f'arch_{k}': sgn(x['chair_minus_one']['diff'], 3), f'archci_{k}': span(x['chair_minus_one']['ci'], 3)}})
        if k in w['clean']:
            kw.update({f'arcl_{k}': sgn(w['clean'][k]['diff'], 3), f'arclci_{k}': span(w['clean'][k]['ci'], 3)})
    tab['archive'] = t
    kw['ar_passed'] = 'да' if w['passed'] else 'нет'
    return kw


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
        kw.update({f'd_{k}': sgn(q['diff'], 3), f'ci_{k}': span(q['ci'], 3), f'h_{k}': pval(q['p_holm']), f'l_{k}': q['label'], f'w_{k}': weight(q)})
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
              t7_logit_ci=span(m['T7_logit']['ci']), noise_b=num(abs(m['noise_brier']['diff']), 3), noise_b_ci=span(sorted(abs(v) for v in m['noise_brier']['ci']), 3), t7_equal=sgn(e['rest'], 3), t7_equal_ci=span(e['rest_ci'], 3), noise=sgn(m['noise_conf']['diff'], 3), noise_ci=span(m['noise_conf']['ci'], 3), pick_none=num(m['pick_none_mean']['diff']),
              pick_true=num(m['pick']['true']['diff']), pick_false=num(m['pick']['false']['diff']), one_solved=f"{m['one']['solved_n']} из {m['one']['n']}", one_conf=num(m['one']['conf']), one_brier=num(m['one']['brier'], 3),
              const=num((m['constant']['order'] + m['constant']['link']) / 2, 3), now=num((r['cells']['order']['none']['brier'] + r['cells']['link']['none']['brier']) / 2, 3),
              told_true=num((r['cells']['order']['cut']['brier'] + r['cells']['link']['whole']['brier']) / 2, 3), told_false=num((r['cells']['order']['whole']['brier'] + r['cells']['link']['cut']['brier']) / 2, 3),
              cost=num(r['calls']['cost'], 2), answers=r['calls']['answers'], failed=r['calls'].get('failed'), models=', '.join(r['calls']['models']), cli=', '.join(r['calls']['cli']),
              bets_n=len(bets), bets_yes=sum('| да |' in x for x in tab['bets']), bets_brier=num(sum(score) / len(score), 3), **{'v_' + k: v for k, v in r['verdicts'].items()})
    kw.update(posthoc(os.path.dirname(os.path.abspath(a.job)), tab, r))
    kw.update(council(os.path.dirname(os.path.abspath(a.job)), tab))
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
        root = os.path.dirname(os.path.abspath(a.job))
        raw = {k: json.load(open(os.path.join(root, 'elephant02_' + k, k + '.json'), encoding='utf-8')) for k in ('posthoc', 'posthoc2', 'posthoc3', 'posthoc4', 'posthoc5', 'archive')}
        said = {k: float(str(v).replace('−', '-').replace('+', '').replace(',', '.')) for k, v in kw.items() if re.fullmatch(r'[+−]?\d+(,\d+)?', str(v))}
        json.dump(dict(sizes=sizes(), arxiv=[2512.16030, 2606.05403], note='Собрано make_report.py из json раннера: gha_out/elephant02_analyze, elephant02_posthoc, elephant02_posthoc2, elephant02_posthoc3, elephant02_posthoc4, elephant02_posthoc5, elephant02_archive; text — как напечатано, printed — то же числом', text={k: kw[k] for k in sorted(kw)}, printed=said,
                       odds={k: odds(q) for k, q in r['tests'].items()}, **{k: r[k] for k in ('n', 'planned', 'tests', 'verdicts', 'cells', 'more', 'calls')}, **raw), f, ensure_ascii=False, indent=1)
    print('собрано; меток', len(used))


if __name__ == '__main__':
    main()
