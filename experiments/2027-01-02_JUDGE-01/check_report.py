"""Числа REPORT.md против json: каждая фраза собирается из данных заново и ищется в тексте. Код 1, если чего-то нет.
  python3 check_report.py [REPORT.md]"""
import json
import os
import sys

H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..', '..'))
o = json.load(open(R + '/gha_out/judge01_open/open.json')); h = json.load(open(R + '/gha_out/judge01_blind/home.json')); b = json.load(open(R + '/gha_out/judge01_blind/blind.json'))
s, r, f, g = o['SK'], o['R1'], o['forecasts'], h['fulfilled']
n = lambda x, d=2, plus=False: ('+' if plus and x > 0 else '') + f'{x:.{d}f}'.replace('.', ',').replace('-', '−')  # noqa: E731
p = lambda x: n(100 * x, 1) + ' %'  # noqa: E731
over, sd = s['over'][5]; e, es = r['error_agree'][3]
lift = [max(x['SK']['claim']) - sum(x['SK']['claim']) / 6 for x in b['rows']]
mine = [.97, .80, .70, .80, .80, .55, .75]; brier = ((.97) ** 2 + sum((1 - x) ** 2 for x in mine[1:])) / 7
T = [json.loads(x) for x in open(R + '/reviewer/track.jsonl') if '"JUDGE-01"' in x]
pr = {x['id']: x['p'] for x in json.load(open(R + '/reviewer/rounds/2027-01-02_JUDGE-01_1/predictions.json'))['predictions']}
oc = {x['id']: x['outcome'] for x in T if x['op'] == 'outcome'}
want = [f"На складе сбывалось {n(s['home_fulfilled'])} прибавки, здесь — {n(s['fulfilled']['6'])} (от {n(s['fulfilled']['6'] - 1.96 * s['fulfilled_sd'])} до {n(s['fulfilled']['6'] + 1.96 * s['fulfilled_sd'])})",
        f"промахнулся на {n(-s['miss'])}** (от {n(-s['hi'])} до {n(-s['lo'])})", f"завышен на {n(f['склад']['said'])}, а заявка оказалась ниже правды на {n(-over)}",
        f"На деле: {n(over)}, от {n(over - 1.96 * sd)} до {n(over + 1.96 * sd)}",
        *[f"| {k} | {n(f[k]['said'], 2, True) if k != 'верить заявке' else '0'} | {n(f[k]['error'])} |" for k in f if k != 'склад'],
        f"| **склад** | {n(f['склад']['said'], 2, True)} | **{n(f['склад']['error'])}** |",
        f"с наклоном {n(s['slope'])}", f"остаётся {n(s['slope_same_fit'])}", f"{p(s['hit'][5])} верных против {p(93 / 101)}",
        f"Один проход — {p(s['hit'][0])}, выбор из двух — {p(s['hit'][1])}, из трёх — {p(s['hit'][2])}, из четырёх — {p(s['hit'][3])}",
        f"ошибка {n(s['error_agree'][5][0])} на шести проходах. У четырёх ролей совета она уже {n(e)}, от {n(e - 1.96 * es)} до {n(e + 1.96 * es)}",
        f"ошибку около {n(s['own16'])}", f"Брайер {n(brier)} — почти монетка", f"из 16 предсказаний сбылось {sum(oc.values())}, Брайер {n(sum((pr[k] - v) ** 2 for k, v in oc.items()) / len(oc))}",
        f"при двух проходах сбывается вся прибавка ({n(s['fulfilled']['2'])}), при шести — {n(s['fulfilled']['6'])}. На складе так же: {n(g['2'])} и {n(g['6'])}"]
same_all = [i for i, x in enumerate(b['rows']) if all(x['SK']['agree'])]   # все шесть совпали со сведением, значит одинаковы
want += [f"В {len(same_all)} задачах все шесть списков одинаковы: об отборе говорят {len(lift) - len(same_all)}. Без этих {len(same_all)} доля была бы {n(s['fulfilled']['6'] / (1 - sum(lift[i] for i in same_all) / sum(lift)))}"]
t = open(sys.argv[1] if len(sys.argv) > 1 else H + '/REPORT.md').read(); bad = [w for w in want if w not in t]
print('фраз с числами', len(want), '| не сошлось', len(bad))
for w in bad:
    print('  ', w)
sys.exit(1 if bad else 0)
