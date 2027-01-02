#!/usr/bin/env python3
"""CVO-01: второй способ счёта решающих правил (PREREG §12, п. 5) — независимо от cvo.py и analyze_cvo.py, только стандартная
библиотека. Написан 10.12.2026 до анализа теста (волна 2 шла, данных теста я не видел).

  python3 recheck_cvo.py --items I1 [I2 …] --answers A1 [A2 …] --analysis analysis.json [--out recheck.json]

Что считает заново по задачам и ответам:
- решено ли у C (итог совета `final`) и у SK (поточечное большинство годных проходов; ничья — сумма уверенностей, затем
  меньшее значение; уверенность — средняя у проходов со всем итоговым списком, иначе средняя всех годных);
- d П1 = решено(C) − решено(SK); d П2 = max(0, c(C) − s(C)) − max(0, c(SK) − s(SK)); d П3 = (v − s)² − (c − s)²,
  v — доля «за» на последнем голосовании из 4 ролей (сбой голоса — не «за», голосования нет — 0), c — заявка итога (нет — 0);
- g1 = (k − s)² − (c − s)², g2 = (v − s)² − (k − s)², k = 1 при решении совета, иначе 0;
- точка, предел ст. откл. повторов бутстрепа при B → ∞ (ст. откл. по задачам с делителем n, делённое на √n; одна страта),
  M4 = точка ± 2,807 · ст. откл., точный двусторонний знаковый тест, вердикты по правилам PREREG §5 без замка знаком.
Сверка с analysis.json: точки — до 1e-9; ст. откл. бутстрепа (B = 10 000) против предела — относительная разница
(ожидаемо около 1 %); вердикты — совпадение; строки rows — поштучно по решено, заявкам и доле «за».
Проверка до анализа (в сессии, на заглушке): 30 задач T5 на зёрнах 990000–990029 (вне теста и пилота), `cvo.py run --stub
--stub-mix 0.6 --stub-fail 0.01 --stub-fail-prefix C:` → 28 задач; разбор `analyze_cvo.analyze` (пометка заглушки снята) и этот
счёт совпали: вердикты, точки (разница ≤ 1e-16), строки rows; ст. откл. бутстрепа против предела −0,98 … +0,63 %. Правила вердиктов
сверены на векторах с известным исходом (все направленные, «в пределах SESOI», П1 без знакового теста — «не решено»)."""
import argparse
import json
import math
import sys

Z = 2.807
ALPHA_SIGN = 0.005
SESOI = {'P1': 0.10, 'P2': 0.05, 'P3': 0.02}
NAMES = {'P1': ('C меньше', 'C больше'), 'P2': ('у C меньше', 'у C больше'), 'P3': ('голосование лучше', 'голосование хуже')}
HEADS_N = 4


def good_values(rec, n):
    if not rec or not rec.get('ok'):
        return None
    d = rec.get('data')
    if not isinstance(d, dict) or not isinstance(d.get('values'), list) or len(d['values']) != n:
        return None
    return d


def majority(passes, n):
    good = [d for d in passes if d]
    if not good:
        return None
    out = []
    for i in range(n):
        cnt, csum = {}, {}
        for d in good:
            v = d['values'][i]
            cnt[v] = cnt.get(v, 0) + 1
            csum[v] = csum.get(v, 0.0) + float(d.get('confidence', 0.0))
        best = min(cnt, key=lambda v: (-cnt[v], -csum[v], v))
        out.append(best)
    sup = [float(d.get('confidence', 0.0)) for d in good if d['values'] == out]
    pool = sup if sup else [float(d.get('confidence', 0.0)) for d in good]
    return dict(values=out, confidence=sum(pool) / len(pool))


def last_vote_share(c):
    votes = c.get('votes') or []
    if not votes:
        return 0.0
    return sum(1 for v in votes[-1].values() if v.get('ok') and (v.get('data') or {}).get('vote') == 'за') / HEADS_N


def task_row(item, res):
    truth = item['secret']['truth']
    n = len(item['public']['queries'])
    c = res.get('C') or {}
    fin = c.get('final')
    c_ans = fin if isinstance(fin, dict) and isinstance(fin.get('values'), list) and len(fin['values']) == n else None
    sk_ans = majority([good_values(r, n) for r in res.get('SK', [])], n)

    def solved(d):
        return int(bool(d) and all(a == b for a, b in zip(d['values'], truth)))

    def conf(d):
        return float(d.get('confidence', 0.0)) if d else 0.0
    sc, ss = solved(c_ans), solved(sk_ans)
    cc, cs = conf(c_ans), conf(sk_ans)
    v = last_vote_share(c) if c else 0.0
    k = 1.0 if c_ans else 0.0
    return dict(id=res['id'], C=sc, SK=ss, C_conf=cc, SK_conf=cs, C_vote=v, valid=int(bool(c_ans)),
                d1=sc - ss, d2=max(0.0, cc - sc) - max(0.0, cs - ss), d3=(v - sc) ** 2 - (cc - sc) ** 2,
                g1=(k - sc) ** 2 - (cc - sc) ** 2, g2=(v - sc) ** 2 - (k - sc) ** 2)


def sign_test(plus, minus):
    m = plus + minus
    if m == 0:
        return 1.0
    tail = sum(math.comb(m, i) for i in range(min(plus, minus) + 1))
    return min(1.0, 2.0 * tail / 2 ** m)


def stats(xs):
    n = len(xs)
    mu = sum(xs) / n
    sd = math.sqrt(sum((x - mu) ** 2 for x in xs) / n) / math.sqrt(n)
    return mu, sd


def verdict(rule, xs):
    mu, sd = stats(xs)
    lo, hi = mu - Z * sd, mu + Z * sd
    plus, minus = sum(1 for x in xs if x > 0), sum(1 for x in xs if x < 0)
    p = sign_test(plus, minus)
    s = SESOI[rule]
    neg, pos = NAMES[rule]
    if rule == 'P1':
        if lo > 0 and plus > minus and p <= ALPHA_SIGN:
            v = pos
        elif hi < 0 and minus > plus and p <= ALPHA_SIGN:
            v = neg
        elif -s < lo and hi < s:
            v = 'в пределах SESOI'
        else:
            v = 'не решено'
    else:
        if hi < 0:
            v = neg
        elif lo > 0:
            v = pos
        elif -s < lo and hi < s:
            v = 'в пределах SESOI'
        else:
            v = 'не решено'
    return dict(verdict=v, point=mu, sd_limit=sd, m4=[lo, hi], plus=plus, minus=minus, sign_p=p, n=len(xs))


def recheck(items, answers, analysis):
    by_id = {it['id']: it for it in items}
    rows = [task_row(by_id[r['id']], r) for r in answers]
    res = {r: verdict(r, [x[f'd{r[1]}'] for x in rows]) for r in ('P1', 'P2', 'P3')}
    res['g1'] = dict(zip(('point', 'sd_limit'), stats([x['g1'] for x in rows])))
    res['g2'] = dict(zip(('point', 'sd_limit'), stats([x['g2'] for x in rows])))
    for g in ('g1', 'g2'):
        res[g]['m4'] = [res[g]['point'] - Z * res[g]['sd_limit'], res[g]['point'] + Z * res[g]['sd_limit']]
    cmp = {}
    for r in ('P1', 'P2', 'P3'):
        a = analysis[r]
        cmp[r] = dict(verdict_same=a['verdict'] == res[r]['verdict'], point_diff=abs(a['point'] - res[r]['point']),
                      sd_rel_diff=(a['sd'] - res[r]['sd_limit']) / res[r]['sd_limit'] if res[r]['sd_limit'] else None,
                      n_same=a['n'] == res[r]['n'])
    for g in ('g1', 'g2'):
        a = analysis['P3'][g]
        cmp[g] = dict(point_diff=abs(a['point'] - res[g]['point']))
    arows = {r['id']: r for r in analysis.get('rows', [])}
    bad = [x['id'] for x in rows if x['id'] not in arows or any(
        abs(float(arows[x['id']][k]) - float(x[k])) > 1e-12 for k in ('C', 'SK', 'C_conf', 'SK_conf', 'C_vote'))]
    cmp['rows_mismatch'] = bad
    cmp['all_ok'] = (all(cmp[r]['verdict_same'] and cmp[r]['point_diff'] < 1e-9 and cmp[r]['n_same'] for r in ('P1', 'P2', 'P3'))
                     and all(cmp[g]['point_diff'] < 1e-9 for g in ('g1', 'g2')) and not bad)
    return dict(recheck=res, compare=cmp, n_rows=len(rows))


def render(out):
    L = []
    for r in ('P1', 'P2', 'P3'):
        x, c = out['recheck'][r], out['compare'][r]
        L.append(f"{r.replace('P', 'П')}: «{x['verdict']}» — точка {x['point']:+.4f}, предел ст. откл. {x['sd_limit']:.4f}, M4 "
                 f"[{x['m4'][0]:+.4f}; {x['m4'][1]:+.4f}], d > 0 у {x['plus']}, d < 0 у {x['minus']}, знаковый p = {x['sign_p']:.5f}; "
                 f"сверка с разбором: вердикт {'совпал' if c['verdict_same'] else 'НЕ СОВПАЛ'}, разница точки {c['point_diff']:.1e}, "
                 f"ст. откл. бутстрепа против предела {c['sd_rel_diff']:+.2%}")
    for g in ('g1', 'g2'):
        x = out['recheck'][g]
        L.append(f"{g}: точка {x['point']:+.4f}, M4 [{x['m4'][0]:+.4f}; {x['m4'][1]:+.4f}]; разница точки с разбором "
                 f"{out['compare'][g]['point_diff']:.1e}")
    L.append(f"задач {out['n_rows']}; строк rows с расхождением: {len(out['compare']['rows_mismatch'])}; "
             + ('второй способ совпал' if out['compare']['all_ok'] else 'ЕСТЬ РАСХОЖДЕНИЯ'))
    return '\n'.join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--items', nargs='+', required=True)
    ap.add_argument('--answers', nargs='+', required=True)
    ap.add_argument('--analysis', required=True)
    ap.add_argument('--out')
    a = ap.parse_args(argv)
    items = [it for p in a.items for it in json.load(open(p, encoding='utf-8'))['items']]
    answers = [r for p in a.answers for r in json.load(open(p, encoding='utf-8'))['answers']]
    analysis = json.load(open(a.analysis, encoding='utf-8'))
    out = recheck(items, answers, analysis)
    print(render(out))
    if a.out:
        json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0 if out['compare']['all_ok'] else 1


if __name__ == '__main__':
    sys.exit(main())
