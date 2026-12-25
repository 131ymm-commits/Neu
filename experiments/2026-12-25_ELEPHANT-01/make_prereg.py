#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-01: собирает PREREG-ELEPHANT-01.md. Все числа — из json раннера, ни одного руками.

  python3 make_prereg.py --job ../../gha_out/elephant01_pilot --check ../../gha_out/elephant01_check2 --out PREREG-ELEPHANT-01.md
"""
import argparse
import hashlib
import json
import math
import os
import re

import elephant_prompts as P
import elephant_world as W

HERE = os.path.dirname(os.path.abspath(__file__))
ARM = {'one:high': 'одна голова, high', 'order:medium': 'группа, разрез поперёк', 'link:medium': 'группа, разрез по связям',
       'talk:medium': 'группа с обменом', 'one:medium': 'одна голова, medium', 'one:low': 'одна голова, low', 'vote4:low': 'четыре копии, low'}
CELL = {'S': 'короткая', 'L': 'длинная', 'XL': 'очень длинная'}
CODE = ['elephant_world.py', 'elephant_check.py', 'elephant_prompts.py', 'elephant_run.py', 'elephant_analyze.py', 'recheck.py', 'elephant_stub.py',
        'elephant_power.py', 'make_scenarios.py', 'test_elephant.py', 'analyze_job.sh', 'config_test.json', 'scenarios.json', 'bets.json']


def num(x, k=2):
    if x is None:
        return '—'
    s = f'{0.0 if round(x, k) == 0 else x:.{k}f}'.replace('.', ',').replace('-', '−')
    return s


def sha(name):
    with open(os.path.join(HERE, name), 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def load(*p):
    with open(os.path.join(*p), encoding='utf-8') as f:
        return json.load(f)


def bits(power, alpha):
    return math.log2(max(power, 1e-4) / alpha), math.log2(max(1 - power, 1e-4) / (1 - alpha))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--job', required=True)
    ap.add_argument('--check', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    cfg, sc = load(HERE, 'config_test.json'), load(HERE, 'scenarios.json')
    pilot, bets = load(a.job, 'results.json'), load(HERE, 'bets.json')
    with open(os.path.join(HERE, 'prereg_text.md'), encoding='utf-8') as f:          # текст блоками: строка «<!-- имя -->», затем блок
        parts = re.split(r'^<!-- ([a-z_]+) -->\n', f.read(), flags=re.M)
    notes = {k: v.strip() for k, v in zip(parts[1::2], parts[2::2])}
    used = set()
    power = {k: load(a.job, f'power_{k}.json')['scenarios'][k] for k in sc}
    reps = load(a.job, 'power_pilot.json')['reps']
    out = []
    w = out.append

    n = {c: len(W.parse_seeds(x['seeds'])) for c, x in cfg['cells'].items()}
    tests = {q['name']: q for q in cfg['tests']}

    def frag(name, **kw):
        t = notes[name]
        used.add(name)
        for k, v in kw.items():
            t = t.replace('{' + k + '}', str(v))
        assert not re.search(r'\{[A-Za-zА-Яа-я_]+\}', t), (name, re.findall(r'\{[A-Za-zА-Яа-я_]+\}', t))
        w(t)
        w('')

    def pilot_table(cell):
        w(f'| {CELL[cell]} папка | решено | уверенность | потеря связей | цена, $ |')
        w('|---|---|---|---|---|')
        for arm, s in ((x, pilot['cells'][cell][x]) for x in ARM if x in pilot['cells'][cell]):
            w(f"| {ARM[arm]} | {s['solved_n']} из {s['n']} | {num(s['conf'])} | {num(s['leak']['value'])} | {num(s['cost'], 3)} |")
        w('')

    sizes = {c: W.make(W.parse_seeds(x['seeds'])[0], fill=x['fill'], **x['world']) for c, x in cfg['cells'].items()}
    inp = {c: pilot['cells'][c]['one:high']['inp'] for c in cfg['cells']}
    kw = dict(nS=n['S'], nL=n['L'], nXL=n['XL'], seedsS=cfg['cells']['S']['seeds'], seedsL=cfg['cells']['L']['seeds'], seedsXL=cfg['cells']['XL']['seeds'],
              mS=len(sizes['S']['memos']), mL=len(sizes['L']['memos']), mXL=len(sizes['XL']['memos']),
              tS=round(inp['S'] / 1000), tL=round(inp['L'] / 1000), tXL=round(inp['XL'] / 1000), reps=reps,
              tests=len(tests), alpha=num(cfg['alpha']), limit=cfg['limit'])
    # цена задачи — все её вызовы в пилоте без ветвей, которых в тесте нет
    # (в цену голосования входит первая копия — «одна голова, low»; она в тесте остаётся)
    gone = lambda c: [x for x in pilot['cells'][c] if x not in cfg['cells'][c]['arms']]
    price = {c: pilot['task_cost'][c] - sum(pilot['cells'][c][x]['cost'] - (pilot['cells'][c]['one:low']['cost'] if x.startswith('vote') else 0) for x in gone(c)) for c in cfg['cells']}
    kw.update({'price' + c: num(x) for c, x in price.items()}, price=round(sum(price[c] * n[c] for c in price)))
    truth = [re.findall(r'задач (\d+), расхождений (\d+)', open(os.path.join(a.check, f'truth_{x}.txt'), encoding='utf-8').read())[-1] for x in ('short', 'long', 'xl')]
    mut, cue, cuts = load(a.check, 'mutants.txt'), load(a.check, 'cues.txt'), load(a.job, 'cuts.txt')
    for k in ('order', 'link'):
        kw.update({f'cut_{k}': f"{cuts[k]['size'][0]}–{cuts[k]['size'][1]} записок, {cuts[k]['core'][0]}–{cuts[k]['core'][1]} о площадках, {num(cuts[k]['one'])}"}, cut_n=cuts[k]['n'])
    kw.update(check_line=f'{sum(int(x) for x, _ in truth)} задач трёх длин, расхождений {sum(int(y) for _, y in truth)}', reps_perm=cfg['nperm'],
              mut_rule=round(100 * mut['rule']), mut_event=round(100 * mut['event']), mut_fix=round(100 * mut['fix']), cue_n=cue['n'],
              cue_lo=num(min(cue['place'] + [cue['first'], cue['last']])), cue_hi=num(max(cue['place'] + [cue['first'], cue['last']])))
    xl = pilot['cells']['XL']
    for k, arm in (('link', 'link:medium'), ('one', 'one:high')):
        kw.update({f'costXL_{k}': num(xl[arm]['cost'], 3), f'baseXL_{k}': num(xl[arm]['base'], 3), f'outXL_{k}': f"{round(xl[arm]['out'] / 1000)} тыс.",
                   f'brier_{k}': num(xl[arm]['brier'], 3), f'gap_{k}': num(xl[arm]['gap'], 0), f'corr_{k}': num(xl[arm]['gap_corr'])})
    one, big = xl['one:high'], [r for c in cfg['cells'] for x, s in pilot['cells'][c].items() if x in cfg['cells'][c]['arms'] for r in [(c, x, s['cost'] / s['base'])] if r[2] > 1.01]
    assert [r[:2] for r in big] == [('XL', 'one:high')], big                                  # надбавку платит только одна голова на очень длинной папке
    kw.update(n_order=xl['order:medium']['solved_n'], n_one=one['solved_n'], gap_true=num(one['gap_true'], 0), short=num(one['solved_short']), long=num(one['solved_long']),
              out_min=round(one['out_range'][0] / 1000), out_max=round(one['out_range'][1] / 1000))
    sign = lambda x: ('+' if x > 0 else '') + num(x)
    for k in ('S3', 'L3', 'X6'):
        q = pilot['tests'][k]
        kw.update({f'd_{k}': sign(q['diff']), f'ps_{k}': sign(q['part_solved']), f'pc_{k}': sign(q['part_conf']), f'self_{k}': sign(q['self_a'])})
    with open(os.path.join(a.job, 'recheck.txt'), encoding='utf-8') as f:
        kw['recheck_line'] = f.read().strip().splitlines()[-1].replace('пересчёт другим кодом: ', '')
    kw['council'] = open(os.path.join(HERE, 'council_note.md'), encoding='utf-8').read().strip()
    leak = {c: {arm: s['leak']['value'] if s['leak'] else None for arm, s in x.items()} for c, x in pilot['cells'].items()}
    for c in leak:
        for arm, v in leak[c].items():
            kw[f"leak_{c}_{arm.split(':')[0]}_{arm.split(':')[1]}"] = num(v)

    frag('head', **kw)
    frag('why', **kw)
    frag('seen', **kw)
    for c in cfg['cells']:
        pilot_table(c)
    frag('after_pilot', **kw)
    frag('design', **kw)
    w('**Поручение одной головы** (дословно, вместо записок — многоточие):')
    w('')
    t = sizes['S']
    w('```')
    w(P.one(t).replace(W.render(t['memos']), '…'))
    w('```')
    w('')
    w('**Поручение головы с куском** — то же описание задачи, затем:')
    w('')
    w('```')
    w(P.head(t, 'order', 1).replace(P._task(t) + '\n\n', '').replace(W.render(W.split(t, 'order')[0]), '…'))
    w('```')
    w('')
    frag('order_of_work', **kw)
    w('**Суммы sha256** (первые 12 знаков; полные — `registered.sha256`): ' + '; '.join(f'`{x}` {sha(x)[:12]}' for x in CODE) + '.')
    w('')
    frag('checks', **kw)
    w('| № | Гипотеза | Папка, задач | Предсказано | Мера | Мощность: пилот / 0,25 / 0,15 |')
    w('|---|---|---|---|---|---|')
    M = {'solved': 'решено', 'selfdec': 'уверенность − решено', 'over': 'завышение'}
    for k, q in tests.items():
        pw = [power[s]['marks'][k].get('А', 0) for s in ('pilot', 'mid', 'least')]
        w(f"| {k} | {q['hyp']} | {CELL[q['cell']]}, {n[q['cell']]} | {ARM[q['a']]} > {ARM[q['b']]} | {M[q['measure']]} | {' / '.join(num(x) for x in pw)} |")
    w('')
    w('| Гипотеза | подтверждена: пилот / 0,25 | хотя бы частично: пилот / 0,25 | опровергнута, если всё наоборот (−0,25) |')
    w('|---|---|---|---|')
    part = lambda s, h: sum(power[s]['verdicts'][h].get(x, 0) for x in ('подтверждена', 'подтверждена частично'))
    for h in sorted({q['hyp'] for q in tests.values()}, key=lambda x: (x == 'R', x)):
        w(f"| {h} | {num(power['pilot']['verdicts'][h].get('подтверждена', 0))} / {num(power['mid']['verdicts'][h].get('подтверждена', 0))} | "
          f"{num(part('pilot', h))} / {num(part('mid', h))} | {num(power['rival']['verdicts'][h].get('опровергнута', 0))} |")
    w('')
    eq = {q['name']: q for q in cfg.get('same', [])}
    w('| Равнозначность | Папка | Сравнение | граница | «разницы нет»: при равных 0,9 / как в пилоте |')
    w('|---|---|---|---|---|')
    for k, q in eq.items():
        w(f"| {k} | {CELL[q['cell']]} | {ARM[q['a']]} и {ARM[q['b']]} | ±{num(q['margin'])} | {num(power['null90']['same'][k].get('разницы нет', 0))} / {num(power['pilot']['same'][k].get('разницы нет', 0))} |")
    w('')
    frag('power_note', **kw)
    frag('false_level', any90=num(power['null90']['any_mark'], 3), any50=num(power['null50']['any_mark'], 3), **kw)
    frag('weights', **kw)
    w('| № | «А» | «не различены» |')
    w('|---|---|---|')
    fl = cfg['alpha'] / len(tests)
    for k in tests:
        b = bits(power['least']['marks'][k].get('А', 0), fl)
        w(f'| {k} | {num(b[0], 1)} | {num(b[1], 1)} |')
    w('')
    frag('descriptive', **kw)
    frag('gates', **kw)
    frag('literature', **kw)
    w('## 9. Мои ожидания (до теста)')
    w('| Ожидание | Вероятность |')
    w('|---|---|')
    for b in bets:
        w(f"| {b['text']} | {num(b['p'])} |")
    w('')
    frag('limits', **kw)
    frag('council', **kw)
    assert used == set(notes), ('блоки не использованы', set(notes) - used)
    with open(a.out, 'w', encoding='utf-8') as f:
        f.write('\n'.join(out).rstrip() + '\n')
    print('записано', a.out, 'строк', len(out))


if __name__ == '__main__':
    main()
