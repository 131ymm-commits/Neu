#!/usr/bin/env python3
"""CVO-01: разбор пилота (DESIGN.md §6, «Что смотрю»). Считается на GitHub Actions; в сессии — только проверка на заглушках.

  python3 pilot_report.py --items ITEMS.json [ITEMS2.json …] --answers ANSWERS.json [ANSWERS2.json …] --out REPORT.json
                          [--templates T6] [--budget-left-usd 7.4] [--sesoi 0.10]

Несколько файлов ответов сводятся в один только при одной настройке прогона (модель, ветви, k, раунды, max_tokens, effort);
--templates оставляет в разборе задачи только этих шаблонов.

Пишет json и печатает сводку:
- доли решённых по шаблонам — ветви и отдельные проходы (SK, роли раундов 1 и 2);
- динамика совета по шагам: раунд 1 → раунд 2 → синтез → итог; сколько верных ответов портится и сколько чинится;
- голосование как оценщик: «за» при верном и при неверном решении;
- цена и K для равной цены (DESIGN.md §3): K = округление (средняя цена C / средняя цена одного прохода S4);
- несовпавшие пары и грубая мощность точного знакового теста при SESOI;
- SK из K проходов, как в тесте (K — для равной цены): первые K проходов пилота и доля по всем сочетаниям K из k;
  пара C − SK(K) и мощность по ней (DESIGN.md §6, этап 1c);
- единогласие K проходов, контроль счёта A, сбои, отказы, обрывы, длина ответов;
- ранжирование ролей для B1 (по ID: доля решённых в раунде 1, затем доля верных точек, затем порядок ролей).
Правда — только из задач (поле secret). Из ответов ничего не исполняется: формулы считает интерпретатор cvo.py.
"""
import argparse
import json
import os
import sys
from collections import Counter
from itertools import combinations
from math import comb

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cvo  # noqa: E402

ARMS = ('S1', 'S4', 'SK', 'SK_vec', 'SK_gr', 'SK_grf', 'R', 'R_vec', 'R2', 'C_synth', 'C', 'C_gr', 'A')
PAIRS = (('C', 'SK'), ('C', 'S4'), ('C', 'S1'), ('C', 'R'), ('R2', 'R'), ('C', 'R2'), ('SK', 'S4'), ('S4', 'S1'), ('C', 'SK_vec'))
ALPHAS = (0.05, 0.01, 0.005)          # 0,005 двусторонний = 0,0025 на сторону — уровень решающих правил Neu
N_GRID = (20, 40, 60, 80, 100, 120, 150, 200)
MAX_SUBSETS = 5000                     # больше сочетаний K из k — доля по сочетаниям не считается (C(12, 6) = 924)
CONFIG_KEYS = ('model', 'arms', 'k', 'rounds', 'max_tokens', 'effort', 'stub')


def mean(v):
    v = [x for x in v if x is not None]
    return float(np.mean(v)) if v else None


def kind(label):
    """Вид вызова по метке: S1, A, SK, C:r1, C:r2 (раунды диалога), C:brief, C:synth, C:vote, C:rewrite."""
    for p, k in (('SK:', 'SK'), ('C:r1:', 'C:r1'), ('C:brief', 'C:brief'), ('C:vote', 'C:vote'), ('C:rewrite', 'C:rewrite'),
                 ('C:synth', 'C:synth'), ('C:r', 'C:r2')):
        if label.startswith(p):
            return k
    return label


def call_records(res):
    """Все записи вызовов задачи (словари с полями label и ok)."""
    out = []

    def walk(o):
        if isinstance(o, dict):
            if 'label' in o and 'ok' in o:
                out.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    walk(res)
    return out


def point_acc(item, d):
    """Доля верных точек ответа (все 8); нет ответа — 0."""
    t = item['secret']['truth']
    if not d or len(d.get('values', [])) != len(t):
        return 0.0
    return float(np.mean([int(a == b) for a, b in zip(d['values'], t)]))


def step_code(a, b):
    return {(1, 1): 'сохранён', (1, 0): 'испорчен', (0, 1): 'исправлен', (0, 0): 'не решён'}[(int(a), int(b))]


# ------------------------------------------------------------------------------------------------ доли решённых
def by_template(rows):
    ts = sorted({r['T'] for r in rows})
    out = {}
    for t in ts + ['все']:
        rs = [r for r in rows if t == 'все' or r['T'] == t]
        d = dict(n=len(rs))
        for a in ARMS:
            v = [r['arms'][a]['solved'] for r in rs if a in r['arms']]
            if v:
                d[a] = mean(v)
        for a in ('S1', 'S4', 'C', 'A'):
            if any(a in r['arms'] for r in rs):
                d[f'{a}_acc_in'] = mean([r['arms'][a]['acc_in'] for r in rs if a in r['arms']])
                d[f'{a}_acc_far'] = mean([r['arms'][a]['acc_far'] for r in rs if a in r['arms']])
        for nm in ('oracle_K', 'oracle_R', 'unanimous_K', 'unanimous_R'):
            v = [r[nm] for r in rs if nm in r]
            if v:
                d[nm] = mean(v)
        out[t] = d
    return out


def pass_level(items_by, answers):
    """Каждый проход SK и каждая роль раундов 1 и 2 — отдельно: доля решённых по шаблонам; формула и значения проходов SK."""
    acc = {}
    for res in answers:
        it = items_by[res['id']]
        n = len(it['public']['queries'])
        for t in (it['T'], 'все'):
            e = acc.setdefault(t, dict(sk=[], sk_item=[], r1={h: [] for h in cvo.HEADS}, r2={h: [] for h in cvo.HEADS},
                                       r1_pts={h: [] for h in cvo.HEADS}, sk_formula=Counter(), distinct=[], modal=[]))
            if 'SK' in res:
                ds = [cvo.valid_values(r, n) for r in res['SK']]
                js = [cvo.judge(it, d) for d in ds]
                e['sk'] += [j['solved'] for j in js]
                e['sk_item'].append(mean([j['solved'] for j in js]))
                for j in js:
                    e['sk_formula'][f"формула {j['formula']}, {'решено' if j['solved'] else 'не решено'}"] += 1
                vv = [tuple(d['values']) for d in ds if d]
                if vv:
                    cnt = Counter(vv)
                    e['distinct'].append(len(cnt))
                    e['modal'].append(cnt.most_common(1)[0][1] / len(vv))
            if 'C' in res:
                c = res['C']
                for h in cvo.HEADS:
                    d1 = cvo.valid_values(c['r1'][h], n)
                    e['r1'][h].append(cvo.judge(it, d1)['solved'])
                    e['r1_pts'][h].append(point_acc(it, d1))
                    if c['rounds']:
                        e['r2'][h].append(cvo.judge(it, cvo.valid_values(c['rounds'][-1]['replies'][h], n))['solved'])
    out = {}
    for t, e in sorted(acc.items(), key=lambda kv: (kv[0] == 'все', kv[0])):
        out[t] = dict(sk_passes=len(e['sk']), sk_pass_solved=mean(e['sk']), sk_item_shares=[round(x, 3) for x in e['sk_item']],
                      sk_formula=dict(e['sk_formula']), sk_distinct_vectors=dict(Counter(e['distinct'])),
                      sk_modal_share=mean(e['modal']),
                      r1_solved={h: mean(v) for h, v in e['r1'].items() if v},
                      r1_point_acc={h: mean(v) for h, v in e['r1_pts'].items() if v},
                      r2_solved={h: mean(v) for h, v in e['r2'].items() if v})
    return out


# ------------------------------------------------------------------------------------------------ совет по шагам
def council_dynamics(items_by, answers):
    steps = (('R', 'R2'), ('R2', 'C_synth'), ('C_synth', 'C'), ('R', 'C'))
    tr = {'роль: раунд 1 → раунд 2': Counter()}
    tr.update({f'{a} → {b}': Counter() for a, b in steps})
    status, n_votes, n_rewrites = Counter(), Counter(), Counter()
    votes = []                       # (номер голосования, решение верно, число «за», принято)
    for res in answers:
        if 'C' not in res:
            continue
        it = items_by[res['id']]
        n = len(it['public']['queries'])
        c = res['C']

        def sol(d):
            return cvo.judge(it, d)['solved']
        if c['rounds']:
            for h in cvo.HEADS:
                a = sol(cvo.valid_values(c['r1'][h], n))
                b = sol(cvo.valid_values(c['rounds'][-1]['replies'][h], n))
                tr['роль: раунд 1 → раунд 2'][step_code(a, b)] += 1
        outs = cvo.arm_outputs(it, res)
        for a, b in steps:
            if a in outs and b in outs:
                tr[f'{a} → {b}'][step_code(sol(outs[a]), sol(outs[b]))] += 1
        status[c.get('status') or 'нет'] += 1
        n_votes[len(c.get('votes', []))] += 1
        n_rewrites[len(c.get('rewrites', []))] += 1
        cur = c['synth']['data'] if c.get('synth') and c['synth'].get('ok') else None
        for j, vs in enumerate(c.get('votes', [])):
            valid = [v['data'] for v in vs.values() if v.get('ok')]
            za = sum(1 for v in valid if v['vote'] == 'за')
            votes.append((j + 1, sol(cvo.valid_values(dict(ok=True, data=cur), n)) if cur else 0, za, int(za >= 3 and len(valid) == 4)))
            if j < len(c.get('rewrites', [])):
                w = c['rewrites'][j]
                if w.get('ok'):
                    cur = w['data']
    ev = {}
    for nm, sel in (('все голосования', lambda v: True), ('первое голосование', lambda v: v[0] == 1)):
        vs = [v for v in votes if sel(v)]
        ev[nm] = {lab: dict(n=sum(1 for v in vs if v[1] == k), za_mean=mean([v[2] for v in vs if v[1] == k]),
                             accepted=mean([v[3] for v in vs if v[1] == k]))
                  for lab, k in (('решение верно', 1), ('решение неверно', 0))}
    return dict(transitions={k: dict(v) for k, v in tr.items()}, status=dict(status), n_votes=dict(n_votes),
                n_rewrites=dict(n_rewrites), vote_as_judge=ev)


# ------------------------------------------------------------------------------------------------ цена, вызовы, сбои
def cost_and_calls(answers):
    c_item = [cvo.arm_cost(res, 'C') for res in answers if 'C' in res]
    passes = [float(r.get('cost', 0.0)) for res in answers for r in res.get('SK', [])]
    d = dict(C=mean(c_item), SK=mean([cvo.arm_cost(res, 'SK') for res in answers if 'SK' in res]), S4_pass=mean(passes),
             S1=mean([cvo.arm_cost(res, 'S1') for res in answers if 'S1' in res]),
             A=mean([cvo.arm_cost(res, 'A') for res in answers if 'A' in res]),
             item=mean([cvo.item_cost(res) for res in answers]),
             C_calls=mean([len(call_records(res['C'])) for res in answers if 'C' in res]),
             item_seconds=mean([res.get('seconds') for res in answers]))
    d['K_eq_raw'] = (d['C'] / d['S4_pass']) if d['C'] and d['S4_pass'] else None
    d['K_eq'] = int(round(d['K_eq_raw'])) if d['K_eq_raw'] else None
    if d['K_eq']:
        d['item_test_estimate'] = (d['S1'] or 0.0) + (d['A'] or 0.0) + d['K_eq'] * d['S4_pass'] + d['C']
    kinds = {}
    for res in answers:
        for r in call_records(res):
            e = kinds.setdefault(kind(r['label']), dict(n=0, ok=0, errors=Counter(), stop=Counter(), in_tok=[], out_tok=[],
                                                          seconds=[], cost=0.0))
            e['n'] += 1
            e['ok'] += int(bool(r.get('ok')))
            if r.get('error'):
                e['errors'][('сбой API: ' if r.get('api_error') else '') + str(r['error'])] += 1
            if r.get('stop_reason'):
                e['stop'][r['stop_reason']] += 1
            for f in ('in_tok', 'out_tok', 'seconds'):
                if r.get(f) is not None:
                    e[f].append(r[f])
            e['cost'] += float(r.get('cost', 0.0))
    kd = {}
    for k, e in sorted(kinds.items()):
        ot = e['out_tok']
        kd[k] = dict(n=e['n'], ok_share=e['ok'] / e['n'], errors=dict(e['errors']), stop=dict(e['stop']),
                     in_tok_mean=mean(e['in_tok']), out_tok_mean=mean(ot), out_tok_p90=float(np.percentile(ot, 90)) if ot else None,
                     out_tok_max=max(ot) if ot else None, seconds_mean=mean(e['seconds']),
                     seconds_max=max(e['seconds']) if e['seconds'] else None, cost=e['cost'])
    return d, kd


def truncation_by_template(items_by, answers):
    """Обрывы по max_tokens: по шаблонам и видам вызовов — [обрывов, вызовов]."""
    out = {}
    for res in answers:
        t = items_by[res['id']]['T']
        for tt in (t, 'все'):
            e = out.setdefault(tt, {})
            for r in call_records(res):
                a = e.setdefault(kind(r['label']), [0, 0])
                a[0] += int(r.get('stop_reason') == 'max_tokens')
                a[1] += 1
    return {t: dict(sorted(out[t].items())) for t in sorted(out, key=lambda x: (x == 'все', x))}


# ------------------------------------------------------------------------------------------------ пары и мощность
def discord(rows, a, b):
    z = dict(both=0, only_a=0, only_b=0, none=0)
    for r in rows:
        if a in r['arms'] and b in r['arms']:
            x, y = r['arms'][a]['solved'], r['arms'][b]['solved']
            z[{(1, 1): 'both', (1, 0): 'only_a', (0, 1): 'only_b', (0, 0): 'none'}[(x, y)]] += 1
    n = sum(z.values())
    z.update(n=n, discord=(z['only_a'] + z['only_b']) / n if n else None)
    return z


def _sk_eval(it, ds, n):
    """Решено ли, заявленная уверенность итога (cvo.agg_point: средняя уверенность проходов, давших итоговый список) и доля
    проходов с итоговым списком. Нет годных проходов — (0, 0, 0): ответа нет, заявки нет (как cvo.judge)."""
    agg = cvo.agg_point(ds, n)
    if agg is None:
        return 0, 0.0, 0.0
    j = cvo.judge(it, agg)
    return j['solved'], float(agg['confidence']), float(agg['share'])


def sk_subsets(it, ds, n, kk):
    """Исходы SK по всем сочетаниям kk из len(ds) проходов, в порядке itertools.combinations: (решено, уверенность, доля)."""
    return [_sk_eval(it, [ds[i] for i in sub], n) for sub in combinations(range(len(ds)), kk)]


def vote_share(c):
    """Доля «за» на последнем голосовании совета (из 4 ролей); голосования не было — 0."""
    if not c.get('votes'):
        return 0.0
    last = c['votes'][-1]
    return sum(1 for v in last.values() if v.get('ok') and v['data'].get('vote') == 'за') / len(cvo.HEADS)


def sk_at_k(items_by, answers, rows, K):
    """SK, как в тесте: поточечное большинство K проходов (cvo.agg_point; ничья решается суммой уверенностей и значением,
    от порядка проходов не зависит). По каждой задаче: first — решают ли первые K проходов пилота (и их уверенность, доля
    согласных); exp — средние по всем сочетаниям K из k проходов (полный перебор; если сочетаний больше MAX_SUBSETS — None):
    p = доля решённых, самообман max(0, уверенность − решено) и Брайер (уверенность − решено)² — для заявленной уверенности и
    для доли согласных проходов. C — решил ли совет, его заявленная уверенность (из rows) и доля «за» на последнем голосовании."""
    c_by = {r['id']: r['arms']['C'] for r in rows if 'C' in r['arms']}
    out = []
    if not K:
        return out
    for res in answers:
        if 'SK' not in res or not res['SK']:
            continue
        it = items_by[res['id']]
        n = len(it['public']['queries'])
        ds = [cvo.valid_values(r, n) for r in res['SK']]
        k = len(ds)
        kk = min(K, k)
        first, first_conf, first_share = _sk_eval(it, ds[:kk], n)
        p, exp = None, None
        if comb(k, kk) <= MAX_SUBSETS:
            ev = sk_subsets(it, ds, n, kk)
            p = mean([s for s, _, _ in ev])
            exp = dict(sd_stated=mean([max(0.0, c - s) for s, c, _ in ev]), sd_share=mean([max(0.0, h - s) for s, _, h in ev]),
                       br_stated=mean([(c - s) ** 2 for s, c, _ in ev]), br_share=mean([(h - s) ** 2 for s, _, h in ev]))
        ca = c_by.get(res['id'])
        rec = dict(id=res['id'], T=it['T'], k=k, K=kk, first=first, first_conf=first_conf, first_share=first_share, p=p, exp=exp,
                   C=ca['solved'] if ca else None)
        if ca:
            rec.update(C_conf=float(ca['conf']), C_vote=vote_share(res['C']) if 'C' in res else 0.0)
        out.append(rec)
    return out


def evaluator_summary(sk_rows):
    """Оценщик у ответа: самообман и Брайер совета (заявленная уверенность синтеза; доля «за» на последнем голосовании) и SK(K)
    (заявленная; доля согласных проходов) — средние по сочетаниям K из k. Парные разности C − SK(K) по задачам: среднее
    и ст. откл. разностей (для мощности). Сравниваются пары «заявленная — заявленная» и «голосование — согласие проходов»."""
    rs = [r for r in sk_rows if r['C'] is not None and r['exp'] is not None]
    if not rs:
        return None
    sd = lambda c, s: max(0.0, c - s)                             # noqa: E731
    br = lambda c, s: (c - s) ** 2                                 # noqa: E731
    per = dict(C_sd_stated=[sd(r['C_conf'], r['C']) for r in rs], C_sd_vote=[sd(r['C_vote'], r['C']) for r in rs],
               C_br_stated=[br(r['C_conf'], r['C']) for r in rs], C_br_vote=[br(r['C_vote'], r['C']) for r in rs],
               SK_sd_stated=[r['exp']['sd_stated'] for r in rs], SK_sd_share=[r['exp']['sd_share'] for r in rs],
               SK_br_stated=[r['exp']['br_stated'] for r in rs], SK_br_share=[r['exp']['br_share'] for r in rs])
    out = dict(n=len(rs), **{k: mean(v) for k, v in per.items()})
    for nm, a, b in (('sd_stated', 'C_sd_stated', 'SK_sd_stated'), ('sd_vote_share', 'C_sd_vote', 'SK_sd_share'),
                     ('br_stated', 'C_br_stated', 'SK_br_stated'), ('br_vote_share', 'C_br_vote', 'SK_br_share')):
        d = [x - y for x, y in zip(per[a], per[b])]
        out[f'diff_{nm}'] = mean(d)
        out[f'diff_{nm}_sd'] = float(np.std(d, ddof=1)) if len(d) > 1 else None
    return out


def discord_k(sk_rows):
    """Пара C − SK(K). По первым K проходам — счёт четырёх исходов; по сочетаниям — ожидаемые доли «только C» = C·(1 − p)
    и «только SK» = (1 − C)·p, их сумма — ожидаемая доля несовпавших пар; ожидаемая доля решённых SK(K) — среднее p."""
    rs = [r for r in sk_rows if r['C'] is not None]
    z = dict(both=0, only_a=0, only_b=0, none=0)
    for r in rs:
        z[{(1, 1): 'both', (1, 0): 'only_a', (0, 1): 'only_b', (0, 0): 'none'}[(r['C'], r['first'])]] += 1
    n = len(rs)
    z.update(n=n, discord=(z['only_a'] + z['only_b']) / n if n else None, SK_first_solved=mean([r['first'] for r in rs]),
             C_solved=mean([r['C'] for r in rs]))
    ps = [r for r in rs if r['p'] is not None]
    if ps:
        z['exp_only_a'] = mean([r['C'] * (1 - r['p']) for r in ps])
        z['exp_only_b'] = mean([(1 - r['C']) * r['p'] for r in ps])
        z['exp_discord'] = z['exp_only_a'] + z['exp_only_b']
        z['exp_SK_solved'] = mean([r['p'] for r in ps])
    return z


def sign_p(plus, minus):
    """Точный двусторонний знаковый тест — как в cvo.paired_m4."""
    m = plus + minus
    if m == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(m, i) for i in range(0, min(plus, minus) + 1)) / 2 ** m)


_CRIT = {}


def crit(m, alpha):
    """Наибольшее k ≤ m/2, при котором точный двусторонний знаковый тест (sign_p) отвергает при m несовпавших парах; −1 — никогда.
    p(k) = 2·Σ_{i≤k} C(m, i) / 2^m растёт с k, поэтому достаточно идти от 0 до первого k с p > alpha."""
    key = (m, alpha)
    if key not in _CRIT:
        s, c, tot = 0, -1, 2 ** m
        for k in range(0, m // 2 + 1):
            s += comb(m, k)
            if min(1.0, 2 * s / tot) <= alpha:
                c = k
            else:
                break
        _CRIT[key] = c
    return _CRIT[key]


def power_sign(n, p10, p01, alpha):
    """Мощность точного двустороннего знакового теста при n задачах: задача независимо даёт «a лучше» с вероятностью p10,
    «b лучше» — p01, иначе ничью. Точная сумма по числу несовпавших пар m и числу побед a k: отвергает при k ≤ c или k ≥ m − c."""
    d = p10 + p01
    if d <= 0:
        return 0.0
    q = p10 / d
    tot = 0.0
    for m in range(1, n + 1):
        pm = comb(n, m) * d ** m * (1 - d) ** (n - m)
        c = crit(m, alpha)
        if pm < 1e-15 or c < 0:
            continue
        s = 0.0
        for k in range(0, c + 1):               # k < m/2 всегда: при k = m/2 p = 1, тест не отвергает
            s += comb(m, k) * (q ** k * (1 - q) ** (m - k) + q ** (m - k) * (1 - q) ** k)
        tot += pm * s
    return tot


def power_table(disc, sesoi, n_max=None):
    """Сценарий SESOI: доля несовпавших пар — из пилота (не меньше SESOI), разность долей решённых = SESOI в пользу a."""
    d = max(disc, sesoi)
    p10, p01 = (d + sesoi) / 2, (d - sesoi) / 2
    out = dict(discord_used=d, p10=p10, p01=p01)
    for al in ALPHAS:
        out[f'alpha_{al}'] = {str(n): power_sign(n, p10, p01, al) for n in N_GRID}
        need = next((n for n in range(10, 401, 5) if power_sign(n, p10, p01, al) >= 0.8), None)
        out[f'n_for_0.8_alpha_{al}'] = need
        if n_max:
            out[f'power_at_n_max_alpha_{al}'] = power_sign(n_max, p10, p01, al)
    return out


# ------------------------------------------------------------------------------------------------ сборка
def report(items, ans, sesoi=0.10, budget_left=None):
    items_by = {it['id']: it for it in items}
    answers = ans['answers']
    rows = cvo.score(items, answers)
    pl = pass_level(items_by, answers)
    cost, kinds = cost_and_calls(answers)
    rep = dict(meta={k: ans.get(k) for k in ('model', 'commit', 'error', 'versions', 'seconds', 'cap_usd', 'arms', 'k', 'rounds',
                                             'stub', 'spent_usd', 'calls', 'tokens', 'max_tokens', 'timeout_s', 'effort', 'templates')},
               n_items=len(answers), discarded=ans.get('discarded', []),
               solved_by_template=by_template(rows), pass_level=pl, council=council_dynamics(items_by, answers),
               cost=cost, calls_by_kind=kinds, pairs={f'{a}-{b}': discord(rows, a, b) for a, b in PAIRS})
    r1 = pl.get('все', {}).get('r1_solved', {})
    pts = pl.get('все', {}).get('r1_point_acc', {})
    order = list(cvo.HEADS)
    rep['b1_ranking'] = sorted(r1, key=lambda h: (-r1[h], -(pts.get(h) or 0.0), order.index(h)))
    if cost.get('item_test_estimate') and budget_left is not None:
        rep['n_max_by_budget'] = int(budget_left // cost['item_test_estimate'])
    cs = rep['pairs']['C-SK']
    if cs['n']:
        rep['power_C_SK'] = power_table(cs['discord'], sesoi, rep.get('n_max_by_budget'))
    ts = sorted({r['T'] for r in rows})
    rep['pairs_by_template'] = {t: {f'{a}-{b}': discord([r for r in rows if r['T'] == t], a, b) for a, b in PAIRS[:3] + PAIRS[6:7]}
                                for t in ts}
    rep['power_C_SK_by_template'] = {t: power_table(v['C-SK']['discord'], sesoi, rep.get('n_max_by_budget'))
                                     for t, v in rep['pairs_by_template'].items() if v['C-SK']['n']}
    skk = sk_at_k(items_by, answers, rows, cost.get('K_eq'))
    if skk:
        pair = discord_k(skk)
        rep['SK_K'] = dict(K=cost.get('K_eq'), K_used=sorted({r['K'] for r in skk}), k_pilot=sorted({r['k'] for r in skk}),
                           items=skk, pair=pair, pair_by_template={t: discord_k([r for r in skk if r['T'] == t]) for t in ts},
                           evaluator=evaluator_summary(skk),
                           evaluator_by_template={t: evaluator_summary([r for r in skk if r['T'] == t]) for t in ts})
        # Мощность — по ожидаемой доле несовпавших пар C − SK(K) (сочетания); если её нет — по первым K проходам.
        dd = pair.get('exp_discord', pair['discord'])
        if dd is not None:
            rep['power_C_SKK'] = power_table(dd, sesoi, rep.get('n_max_by_budget'))
        rep['power_C_SKK_by_template'] = {}
        for t, v in rep['SK_K']['pair_by_template'].items():
            d = v.get('exp_discord', v['discord'])
            if d is not None:
                rep['power_C_SKK_by_template'][t] = power_table(d, sesoi, rep.get('n_max_by_budget'))
    rep['truncation_by_template'] = truncation_by_template(items_by, answers)
    rep['sesoi'] = sesoi
    rep['budget_left_usd'] = budget_left
    return rep


def f3(x):
    return '—' if x is None else f'{x:.3f}'


def f5(x):
    return '—' if x is None else f'{x:.5f}'


def render(rep):
    L = []
    m = rep['meta']
    L.append(f"модель {m.get('model')}; задач {rep['n_items']}; отброшено со сбоем API {len(rep['discarded'])}; вызовов {m.get('calls')}; "
             f"потрачено {f3(m.get('spent_usd'))} $ из {m.get('cap_usd')}; ошибка прогона: {m.get('error')}")
    L.append('\nДоли решённых по шаблонам (ветви):')
    cols = [a for a in ARMS if any(a in d for d in rep['solved_by_template'].values())] + ['oracle_K', 'unanimous_K', 'oracle_R']
    L.append('T     n  ' + ' '.join(f'{a:>7}' for a in cols))
    for t, d in rep['solved_by_template'].items():
        L.append(f'{t:<5}{d["n"]:>3}  ' + ' '.join(f'{f3(d.get(a)):>7}' for a in cols))
    L.append('\nПроходы и роли по отдельности:')
    for t, d in rep['pass_level'].items():
        L.append(f"{t}: проходов SK {d['sk_passes']}, решено {f3(d['sk_pass_solved'])}; по задачам {d['sk_item_shares']}; "
                 f"доля моды {f3(d['sk_modal_share'])}; различных списков {d['sk_distinct_vectors']}")
        L.append(f"   раунд 1: " + ', '.join(f'{h} {f3(v)}' for h, v in d['r1_solved'].items()) +
                 ' | раунд 2: ' + ', '.join(f'{h} {f3(v)}' for h, v in d['r2_solved'].items()))
        L.append(f"   формула и значения проходов SK: {d['sk_formula']}")
    c = rep['council']
    L.append('\nСовет по шагам (переходы «решено»):')
    for k, v in c['transitions'].items():
        L.append(f'  {k}: {v}')
    L.append(f"  итог совета: {c['status']}; голосований {c['n_votes']}; переписываний {c['n_rewrites']}")
    for nm, v in c['vote_as_judge'].items():
        L.append(f'  голосование как оценщик, {nm}: ' + '; '.join(f"{lab}: n {x['n']}, «за» в среднем {f3(x['za_mean'])}, принято {f3(x['accepted'])}"
                                                                  for lab, x in v.items()))
    co = rep['cost']
    L.append(f"\nЦена на задачу, $: C {f5(co['C'])} ({f3(co['C_calls'])} вызовов), проход S4 {f5(co['S4_pass'])}, SK {f5(co['SK'])}, "
             f"S1 {f5(co['S1'])}, A {f5(co['A'])}, вся задача {f5(co['item'])}; время задачи {f3(co['item_seconds'])} с")
    L.append(f"K для равной цены: {f3(co['K_eq_raw'])} → {co['K_eq']}; задача теста (S1 + A + K·S4 + C) ≈ {f5(co.get('item_test_estimate'))} $")
    if rep.get('n_max_by_budget') is not None:
        L.append(f"задач теста по остатку {rep['budget_left_usd']} $: {rep['n_max_by_budget']}")
    L.append('\nВызовы по видам:')
    for k, v in rep['calls_by_kind'].items():
        L.append(f"  {k}: n {v['n']}, годных {f3(v['ok_share'])}, ошибки {v['errors']}, stop {v['stop']}, вход {f3(v['in_tok_mean'])}, "
                 f"выход ср. {f3(v['out_tok_mean'])} / 90 % {f3(v['out_tok_p90'])} / макс {v['out_tok_max']}, с ср. {f3(v['seconds_mean'])} / "
                 f"макс {v['seconds_max']}, $ {v['cost']:.4f}")
    L.append('\nПары (обе решили / только первая / только вторая / ни одна; доля несовпавших):')
    for k, v in rep['pairs'].items():
        L.append(f"  {k}: {v['both']} / {v['only_a']} / {v['only_b']} / {v['none']}; {f3(v['discord'])}")
    L.append('\nОбрывы по max_tokens по шаблонам (обрывов / вызовов):')
    for t, v in rep['truncation_by_template'].items():
        L.append(f'  {t}: ' + ', '.join(f'{k} {a}/{b}' for k, (a, b) in v.items()))
    L.append('\nПары по шаблонам (обе / только первая / только вторая / ни одна):')
    for t, v in rep['pairs_by_template'].items():
        L.append(f'  {t}: ' + '; '.join(f"{k} {x['both']}/{x['only_a']}/{x['only_b']}/{x['none']}" for k, x in v.items()))
    L.append(f"\nB1 — роли по раунду 1 (доля решённых, затем доля верных точек): {rep['b1_ranking']}")
    if rep.get('power_C_SK'):
        p = rep['power_C_SK']
        L.append(f"\nГрубая мощность C − SK при SESOI {rep['sesoi']} (несовпавших {f3(p['discord_used'])}): " +
                 '; '.join(f"α {al}: " + ', '.join(f'N {n} → {v:.2f}' for n, v in p[f'alpha_{al}'].items()) +
                           f"; N для 0,8: {p[f'n_for_0.8_alpha_{al}']}" for al in ALPHAS))
    for t, p in rep.get('power_C_SK_by_template', {}).items():
        L.append(f"  {t} (несовпавших {f3(p['discord_used'])}): " + power_line(p, rep.get('n_max_by_budget')))
    sk = rep.get('SK_K')
    if sk:
        p = sk['pair']
        L.append(f"\nSK из K проходов, как в тесте (K = {sk['K']}; взято {sk['K_used']} из {sk['k_pilot']} проходов пилота): "
                 f"решено — первые K {f3(p['SK_first_solved'])}, по сочетаниям K из k {f3(p.get('exp_SK_solved'))}; C {f3(p['C_solved'])}")
        L.append(f"  C − SK(K), первые K: {p['both']} / {p['only_a']} / {p['only_b']} / {p['none']}, несовпавших {f3(p['discord'])}; "
                 f"по сочетаниям: только C {f3(p.get('exp_only_a'))}, только SK {f3(p.get('exp_only_b'))}, несовпавших {f3(p.get('exp_discord'))}")
        for t, v in sk['pair_by_template'].items():
            L.append(f"  {t}: SK(K) по сочетаниям {f3(v.get('exp_SK_solved'))}, C {f3(v['C_solved'])}, несовпавших {f3(v.get('exp_discord'))}")
        for t, e in [('все', sk.get('evaluator'))] + list(sk.get('evaluator_by_template', {}).items()):
            if not e:
                continue
            L.append(f"  оценщик у ответа, {t} (n {e['n']}; SK(K) — средние по сочетаниям): самообман — C заявл. {f3(e['C_sd_stated'])}, "
                     f"C голос. {f3(e['C_sd_vote'])}, SK заявл. {f3(e['SK_sd_stated'])}, SK согл. {f3(e['SK_sd_share'])}; Брайер — C заявл. "
                     f"{f3(e['C_br_stated'])}, C голос. {f3(e['C_br_vote'])}, SK заявл. {f3(e['SK_br_stated'])}, SK согл. {f3(e['SK_br_share'])}")
            L.append(f"    разности C − SK(K) (среднее; ст. откл. разностей): самообман заявл. {f3(e['diff_sd_stated'])} ({f3(e['diff_sd_stated_sd'])}), "
                     f"голос./согл. {f3(e['diff_sd_vote_share'])} ({f3(e['diff_sd_vote_share_sd'])}); Брайер заявл. {f3(e['diff_br_stated'])} "
                     f"({f3(e['diff_br_stated_sd'])}), голос./согл. {f3(e['diff_br_vote_share'])} ({f3(e['diff_br_vote_share_sd'])})")
    if rep.get('power_C_SKK'):
        p = rep['power_C_SKK']
        L.append(f"Мощность C − SK(K) при SESOI {rep['sesoi']} (несовпавших {f3(p['discord_used'])}): " + power_line(p, rep.get('n_max_by_budget')))
    for t, p in rep.get('power_C_SKK_by_template', {}).items():
        L.append(f"  {t} (несовпавших {f3(p['discord_used'])}): " + power_line(p, rep.get('n_max_by_budget')))
    return '\n'.join(L)


def power_line(p, n_max):
    """Строка мощности: по каждому α — N для 0,8 (до 400; «> 400», если не набирается) и мощность при N по остатку бюджета."""
    return '; '.join(f"α {al}: N для 0,8 — {p[f'n_for_0.8_alpha_{al}'] or '> 400'}"
                     + (f", при N = {n_max} — {p[f'power_at_n_max_alpha_{al}']:.2f}" if n_max else '') for al in ALPHAS)


def merge_answers(parts):
    """Файлы ответов одной настройки (CONFIG_KEYS) — в один. Разная настройка или повтор задачи — отказ (ValueError).
    Траты, вызовы, токены, время, пределы и ожидания резерва суммируются; ошибки и коммиты — через «; » и «, »; отброшенные
    (discarded) и не начатые (cut) — списками подряд (разбор пропусков, совет 90), попытки — по файлам (attempts)."""
    base = parts[0]
    for p in parts[1:]:
        diff = [k for k in CONFIG_KEYS if p.get(k) != base.get(k)]
        if diff:
            raise ValueError(f'файлы ответов разной настройки: {diff}')
    ids = [r['id'] for p in parts for r in p['answers']]
    if len(ids) != len(set(ids)):
        raise ValueError('задача повторяется в файлах ответов')
    if len(parts) == 1:
        return base
    out = {k: base.get(k) for k in CONFIG_KEYS}
    out.update(answers=[r for p in parts for r in p['answers']], discarded=[r for p in parts for r in p.get('discarded', [])],
               cut=[r for p in parts for r in p.get('cut', [])], attempts=[int(p.get('attempt', 1)) for p in parts],
               budget_waits=sum(int(p.get('budget_waits', 0)) for p in parts),
               spent_usd=sum(float(p.get('spent_usd', 0.0)) for p in parts), calls=sum(int(p.get('calls', 0)) for p in parts),
               cap_usd=sum(float(p.get('cap_usd', 0.0)) for p in parts), seconds=sum(float(p.get('seconds', 0.0)) for p in parts),
               error='; '.join(str(p['error']) for p in parts if p.get('error')) or None,
               commit=', '.join(str(p.get('commit', '')) for p in parts), versions=base.get('versions'),
               timeout_s=base.get('timeout_s'),
               tokens=dict(input=sum(int(p.get('tokens', {}).get('input', 0)) for p in parts),
                           output=sum(int(p.get('tokens', {}).get('output', 0)) for p in parts)))
    return out


def select_templates(items, ans, templates):
    """Оставить задачи только этих шаблонов — в задачах и в ответах. Траты и вызовы в meta остаются по всем задачам файлов."""
    keep = {it['id'] for it in items if it['T'] in templates}
    return [it for it in items if it['id'] in keep], dict(ans, answers=[r for r in ans['answers'] if r['id'] in keep],
                                                           templates=sorted(templates))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--items', required=True, nargs='+')
    ap.add_argument('--answers', required=True, nargs='+')
    ap.add_argument('--out', required=True)
    ap.add_argument('--templates', default=None, help='через запятую, например T6; без флага — все шаблоны')
    ap.add_argument('--sesoi', type=float, default=0.10)
    ap.add_argument('--budget-left-usd', type=float, default=None)
    a = ap.parse_args(argv)
    items = [it for p in a.items for it in cvo.load_items(p)]
    if len({it['id'] for it in items}) != len(items):
        raise SystemExit('задача повторяется в файлах задач')
    # n0 (число учебных примеров до добора) записан в файле задач, а не в файле ответов: сверяется здесь.
    n0s = sorted({json.load(open(p, encoding='utf-8')).get('n0') for p in a.items}, key=str)
    if len(n0s) > 1:
        raise SystemExit(f'файлы задач с разным n0: {n0s}')
    try:
        ans = merge_answers([json.load(open(p, encoding='utf-8')) for p in a.answers])
    except ValueError as e:
        raise SystemExit(str(e))
    if a.templates:
        items, ans = select_templates(items, ans, set(a.templates.split(',')))
    rep = report(items, ans, sesoi=a.sesoi, budget_left=a.budget_left_usd)
    rep['meta']['n0'] = n0s[0]
    json.dump(rep, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(render(rep))


if __name__ == '__main__':
    main()
