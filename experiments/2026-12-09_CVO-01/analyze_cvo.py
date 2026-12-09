#!/usr/bin/env python3
"""CVO-01 «СОВЕТ-ПРОТИВ-ОДНОЙ»: анализ теста и мощность (PREREG-CVO-01, §5–§6).

Одна функция правила в анализе и в мощности (PREPROMPT §8): rule_p1, rule_p2, rule_p3.
- Анализ: ст. откл. повторов бутстрепа по задачам внутри шаблона, B = 10 000 (m4_values; на бинарных разностях совпадает
  с cvo.paired_m4 до бита — проверка в test_cvo.py).
- Мощность: предел того же ст. откл. при B → ∞ — ст. откл. выборки (ddof 0) / √N (sd_limit). Расхождение с анализом —
  ошибка Монте-Карло бутстрепа, около 1/√(2B) ≈ 0,7 % ст. откл.

Решающие правила (0,0025 на сторону; задачи одного шаблона):
- П1, доля решённых, d = решено(C) − решено(SK); SK — большинство по точкам из K проходов (cvo.agg_point):
  «C больше» — низ M4 > 0 и точный двусторонний знаковый тест по несовпавшим парам p ≤ 0,005 в ту же сторону;
  «C меньше» — верх M4 < 0 и тот же тест; «в пределах SESOI» — M4 внутри (−0,10; 0,10); иначе «не решено».
- П2, самообман max(0, заявленная уверенность − решено) (как experiments/truth.py), d = СО(C) − СО(SK):
  «у C меньше» — верх M4 < 0; «у C больше» — низ M4 > 0; «в пределах SESOI» — M4 внутри (−0,05; 0,05); иначе «не решено».
- П3 (добавлено после пилота этапа 2), голосование совета как оценщик его собственного решения: d = (доля «за» на последнем
  голосовании − решено)² − (заявленная уверенность совета − решено)²; «голосование лучше» — верх M4 < 0; «голосование хуже» —
  низ M4 > 0; «в пределах SESOI» — M4 внутри (−0,02; 0,02) по Брайеру (как OCFEAT-01); иначе «не решено».
Описательно (M4 при 0,005 на сторону): остальные пары ветвей, оценщик по голосованию совета и по согласию проходов, цена.
"""
import argparse
import json
import os
import sys
from collections import Counter
from statistics import NormalDist

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cvo  # noqa: E402
import pilot_report as pr  # noqa: E402

LEVEL = 0.0025                                   # на сторону: решающие правила Neu
Z = NormalDist().inv_cdf(1 - LEVEL)              # 2,80703…
LEVEL_D = 0.005                                  # на сторону: описательные интервалы
Z_D = NormalDist().inv_cdf(1 - LEVEL_D)          # 2,57583…
ALPHA_SIGN = 2 * LEVEL                           # двусторонний знаковый тест: 0,005
SESOI_SOLVED = 0.10
SESOI_SD = 0.05
SESOI_BRIER = 0.02                               # П3, по Брайеру — как в OCFEAT-01 (его DESIGN §4)
B = 10_000
SEED = 20261209
COST_BAND = (0.8, 1.25)                          # цена C / цена SK(K) в тесте; вне полосы — «при неравной цене»
MIN_FRAC = 0.9                                   # доля задач теста, без которой анализа нет (СТОП)
P1_VERDICTS = ('C больше', 'C меньше', 'в пределах SESOI', 'не решено')
P2_VERDICTS = ('у C меньше', 'у C больше', 'в пределах SESOI', 'не решено')
P3_VERDICTS = ('голосование лучше', 'голосование хуже', 'в пределах SESOI', 'не решено')
DESCR_PAIRS = (('C', 'S1'), ('C', 'S4'), ('C', 'B1'), ('C', 'R'), ('R2', 'R'), ('C', 'R2'), ('C', 'C_synth'),
               ('SK', 'S4'), ('S4', 'S1'), ('C', 'SK_vec'), ('SK_gr', 'SK'), ('C_gr', 'C'))
N_GRID = (40, 60, 80, 100, 120, 140, 160, 200, 270, 400, 550, 700)

# Константы регистрации: задаются по пилоту до PREREG (§6) и входят в её хеши. None — анализ не идёт (СТОП).
# parts, workers, est_item_usd, budget_left — разбиение теста на задания и пределы трат (make_jobs_cvo.py: предел части — цена её
# задач × 1,25); на вердикт не влияют. budget_left — остаток бюджета опыта на тест после этапа 2 пилота, уже без $0,3 запаса (SPEND.md).
# По пилоту (DESIGN §6, «Итог этапа 2»; gha_out/cvo01_pilot2/report_all.json, power.json): n0 12 — этап 1d; K = 6 — K_eq 5,969;
# B1 — b1_ranking[0]; N = 101 = 5,9995 // (1,25 · 0,0475106) — правило N; цена задачи 0,047511 — 0,0475106375 вверх до 10⁻⁶ $;
# 4 части по 2 потока — правило частей (повторов SDK и ответов 429 на этапе 2 не было); остаток $5,9995 — SPEND.md.
REG = dict(template='T5', n0=12, seeds=(100000, 100100), K=6, best_head='Левое (формалист)', model=cvo.MODEL_DEFAULT, effort='low',
           max_tokens=32000, rounds=1, arms=['S1', 'SK', 'C', 'A'], parts=4, workers=2, est_item_usd=0.047511,
           budget_left=5.9995)


# ------------------------------------------------------------------------------------------------ статистика
def sign_p(plus, minus):
    """Точный двусторонний знаковый тест (полная сумма биномиальных вероятностей) — тот же, что в pilot_report и cvo.paired_m4."""
    return pr.sign_p(plus, minus)


def m4_values(vals_by_t, z, n_boot=B, seed=SEED):
    """Среднее по задачам и M4: точка ± z·ст. откл. повторов бутстрепа по задачам внутри шаблонов. Тот же цикл и тот же
    поток случайных чисел, что в cvo.paired_m4 (на бинарных разностях — одинаковые повторы)."""
    allv = [v for vs in vals_by_t.values() for v in vs]
    point = float(np.mean(allv))
    rng = np.random.default_rng(seed)
    arr = {t: np.asarray(vs, dtype=float) for t, vs in vals_by_t.items()}
    reps = []
    for _ in range(n_boot):
        s, n = 0.0, 0
        for t, vs in arr.items():
            idx = rng.integers(0, len(vs), len(vs))
            s += float(np.sum(vs[idx]))
            n += len(vs)
        reps.append(s / n)
    sd = float(np.std(reps, ddof=1))
    return dict(n=len(allv), point=point, sd=sd, lo=point - z * sd, hi=point + z * sd)


def sd_limit(x):
    """Предел ст. откл. повторов бутстрепа среднего при B → ∞ (одна страта): ст. откл. выборки (ddof 0) / √n."""
    x = np.asarray(x, dtype=float)
    return float(np.std(x) / np.sqrt(len(x)))


# ------------------------------------------------------------------------------------------------ правила
def rule_p1(point, sd, plus, minus):
    lo, hi = point - Z * sd, point + Z * sd
    p = sign_p(plus, minus)
    inside = bool(-SESOI_SOLVED < lo and hi < SESOI_SOLVED)
    if lo > 0 and plus > minus and p <= ALPHA_SIGN:
        v = 'C больше'
    elif hi < 0 and minus > plus and p <= ALPHA_SIGN:
        v = 'C меньше'
    elif inside:
        v = 'в пределах SESOI'
    else:
        v = 'не решено'
    return dict(verdict=v, point=point, sd=sd, m4=[lo, hi], only_C=plus, only_SK=minus, sign_p=p, inside_sesoi=inside)


def rule_p2(point, sd):
    lo, hi = point - Z * sd, point + Z * sd
    inside = bool(-SESOI_SD < lo and hi < SESOI_SD)
    if hi < 0:
        v = 'у C меньше'
    elif lo > 0:
        v = 'у C больше'
    elif inside:
        v = 'в пределах SESOI'
    else:
        v = 'не решено'
    return dict(verdict=v, point=point, sd=sd, m4=[lo, hi], inside_sesoi=inside)


def rule_p3(point, sd):
    """П3 (после пилота): Брайер доли «за» на последнем голосовании минус Брайер заявленной уверенности того же решения совета."""
    lo, hi = point - Z * sd, point + Z * sd
    inside = bool(-SESOI_BRIER < lo and hi < SESOI_BRIER)
    if hi < 0:
        v = 'голосование лучше'
    elif lo > 0:
        v = 'голосование хуже'
    elif inside:
        v = 'в пределах SESOI'
    else:
        v = 'не решено'
    return dict(verdict=v, point=point, sd=sd, m4=[lo, hi], inside_sesoi=inside)


def d3_of(vote, conf, solved):
    """Разность П3 на задаче: (доля «за» − решено)² − (заявленная уверенность − решено)²."""
    return brier(vote, solved) - brier(conf, solved)


def p3_split(rows):
    """Описательно: точка П3 = вклад верных решений совета + вклад неверных (суммы разностей / N). Правило чтения PREREG §5:
    если «голосование лучше» и вклад верных решений больше половины точки, выигрыш — в основном от заявки ниже 1 на верных
    решениях, а не от того, что голосование отличает неверные."""
    n = len(rows)
    d = [(bool(r['arms']['C']['solved']), d3_of(r['C_vote'], r['arms']['C']['conf'], r['arms']['C']['solved'])) for r in rows]
    return dict(n_wrong=sum(1 for ok, _ in d if not ok), from_correct=sum(x for ok, x in d if ok) / n if n else 0.0,
                from_wrong=sum(x for ok, x in d if not ok) / n if n else 0.0)


P3_MIN_WRONG = 5    # правило чтения 5 PREREG §5: при меньшем числе неверных решений о различении не судить


def p3_reading(p3):
    """Правило чтения 5 (PREREG §5) для вердикта «голосование лучше»: доля вклада верных решений в точке больше 0,5 — выигрыш
    в основном от заявки ниже 1 на верных решениях; иначе — голосование лучше отличает неверные решения (если их не меньше 5)."""
    if p3['verdict'] != 'голосование лучше':
        return None
    share = p3['from_correct'] / p3['point']
    if share > 0.5:
        return (f'доля вклада верных решений {share:.3f} > 0,5: голосование лучше в основном потому, что заявка совета на верных '
                f'решениях ниже 1; что голосование отличает неверные решения, этим правилом не показано')
    if p3['n_wrong'] < P3_MIN_WRONG:
        return (f'доля вклада верных решений {share:.3f} ≤ 0,5, но неверных решений {p3["n_wrong"]} < {P3_MIN_WRONG}: '
                f'о различении неверных решений судить не по чему')
    return f'доля вклада верных решений {share:.3f} ≤ 0,5: голосование лучше отличает неверные решения совета, чем его заявка'


def verdict_text(rule, r):
    """Строка вывода: вердикт, точка, M4 при 0,0025 на сторону; у П1 — несовпавшие пары и p знакового теста."""
    s = f"{rule}: «{r['verdict']}» — точка {r['point']:+.4f}, M4 (0,0025 на сторону) [{r['m4'][0]:+.4f}; {r['m4'][1]:+.4f}]"
    if 'sign_p' in r:
        s += f"; только C {r['only_C']}, только SK {r['only_SK']}, знаковый тест p = {r['sign_p']:.5f}"
    if r['verdict'] in ('C больше', 'C меньше', 'у C меньше', 'у C больше', 'голосование лучше', 'голосование хуже') and r['inside_sesoi']:
        s += '; интервал внутри ±SESOI: эффект меньше SESOI'
    return s


# ------------------------------------------------------------------------------------------------ задачи
def sdec(a):
    """Самообман ветви на задаче: max(0, уверенность − решено) по счёту cvo.judge (нет ответа — уверенность 0)."""
    return max(0.0, float(a['conf']) - float(a['solved']))


def brier(conf, solved):
    return (float(conf) - float(solved)) ** 2


def item_rows(items, answers, best_head):
    """Счёт cvo.score и к нему оценщики у ответа: доля согласных проходов SK (cvo.agg_point) и доля «за» на последнем
    голосовании совета (pilot_report.vote_share)."""
    rows = cvo.score(items, answers, best_head=best_head)
    by_id = {it['id']: it for it in items}
    res_by = {r['id']: r for r in answers}
    for row in rows:
        res = res_by[row['id']]
        n = len(by_id[row['id']]['public']['queries'])
        sk = cvo.agg_point([cvo.valid_values(r, n) for r in res.get('SK', [])], n)
        row['SK_share'] = float(sk['share']) if sk else 0.0
        row['C_vote'] = pr.vote_share(res['C']) if res.get('C') else 0.0
    return rows


def by_t(rows, f):
    out = {}
    for r in rows:
        out.setdefault(r['T'], []).append(float(f(r)))
    return out


def check_inputs(items, ans, reg):
    """СТОП (вердикта нет): регистрация не задана, задачи не те, настройка ответов не та, проходов SK не K, нет ветви."""
    stop = [f'в регистрации не задано {k}' for k in ('n0', 'seeds', 'K', 'best_head') if reg.get(k) is None]
    if stop:
        return dict(stop=stop)
    lo, hi = reg['seeds']
    want = [f"{reg['template']}-{s}" for s in range(lo, hi + 1)]
    got = [it['id'] for it in items]
    if sorted(got) != sorted(want):
        stop.append(f'набор задач не тот: {len(set(got) & set(want))} из {len(want)}, лишних {len(set(got) - set(want))}')
    for it in items:
        g = cvo.make_item(reg['template'], int(it['id'].rsplit('-', 1)[1]), n0=reg['n0'])
        if g['secret'] != it['secret'] or g['public'] != it['public']:
            stop.append(f"{it['id']}: задача не совпала с генератором")
    ids = [r['id'] for r in ans['answers']]
    if len(set(ids)) != len(ids):
        stop.append('повтор задачи в ответах')
    if set(ids) - set(want):
        stop.append(f'в ответах лишние задачи: {len(set(ids) - set(want))}')
    done = len(set(ids) & set(want))
    if done < MIN_FRAC * len(want):
        stop.append(f'готово {done} задач из {len(want)} — меньше доли {MIN_FRAC}')
    for k in ('model', 'effort', 'max_tokens', 'rounds'):
        if ans.get(k) != reg[k]:
            stop.append(f'настройка ответов: {k} = {ans.get(k)!r}, в регистрации {reg[k]!r}')
    if ans.get('k') != reg['K']:
        stop.append(f"настройка ответов: k = {ans.get('k')!r}, в регистрации K = {reg['K']}")
    if sorted(ans.get('arms') or []) != sorted(reg['arms']):
        stop.append(f"ветви ответов {ans.get('arms')}, в регистрации {reg['arms']}")
    if ans.get('stub'):
        stop.append('ответы заглушки')
    for r in ans['answers']:
        if len(r.get('SK') or []) != reg['K']:
            stop.append(f"{r['id']}: проходов SK {len(r.get('SK') or [])}, а не {reg['K']}")
        for a in ('S1', 'A', 'C'):
            if a not in r:
                stop.append(f"{r['id']}: нет ветви {a}")
    return dict(stop=stop, n_planned=len(want), n_done=done, missing=sorted(set(want) - set(ids)))


def with_missing(vals_by_t, missing, v):
    """Разности по шаблонам с пропавшими задачами, заполненными значением v (шаблон — из id «T5-100123»)."""
    out = {t: list(vs) for t, vs in vals_by_t.items()}
    for mid in missing:
        out.setdefault(mid.rsplit('-', 1)[0], []).append(float(v))
    return out


def missing_bounds(rows, missing, plus, minus, n_boot=B, seed=SEED):
    """Описательно, вердикт не меняет: П1, П2 и П3, если все пропавшие задачи — против совета (C не решил, SK решил; самообман
    C больше на 1; Брайер голосования хуже на 1) или за совет (зеркально). «Устойчив» — оба крайних случая дают вердикт основного разбора."""
    if not missing:
        return None
    f1 = lambda r: r['arms']['C']['solved'] - r['arms']['SK']['solved']  # noqa: E731
    f2 = lambda r: sdec(r['arms']['C']) - sdec(r['arms']['SK'])  # noqa: E731
    f3 = lambda r: d3_of(r['C_vote'], r['arms']['C']['conf'], r['arms']['C']['solved'])  # noqa: E731
    res = {}
    for j, (nm, v1, v2) in enumerate((('против C', -1.0, 1.0), ('за C', 1.0, -1.0))):
        s1 = m4_values(with_missing(by_t(rows, f1), missing, v1), Z, n_boot, seed + 50 + j)
        r1 = rule_p1(s1['point'], s1['sd'], plus + (len(missing) if v1 > 0 else 0), minus + (len(missing) if v1 < 0 else 0))
        s2 = m4_values(with_missing(by_t(rows, f2), missing, v2), Z, n_boot, seed + 52 + j)
        r2 = rule_p2(s2['point'], s2['sd'])
        s3 = m4_values(with_missing(by_t(rows, f3), missing, v2), Z, n_boot, seed + 54 + j)
        r3 = rule_p3(s3['point'], s3['sd'])
        res[nm] = dict(P1=r1['verdict'], P1_point=r1['point'], P1_m4=r1['m4'], P2=r2['verdict'], P2_point=r2['point'], P2_m4=r2['m4'],
                       P3=r3['verdict'], P3_point=r3['point'], P3_m4=r3['m4'])
    return dict(n_missing=len(missing), **res)


# ------------------------------------------------------------------------------------------------ анализ
def analyze(items, ans, reg=None, n_boot=B, seed=SEED):
    reg = reg or REG
    chk = check_inputs(items, ans, reg)
    out = dict(meta={k: ans.get(k) for k in ('model', 'effort', 'max_tokens', 'k', 'rounds', 'arms', 'spent_usd', 'calls',
                                             'commit', 'error', 'versions', 'seconds')},
               reg={k: v for k, v in reg.items()}, level=LEVEL, z=Z, level_descr=LEVEL_D, z_descr=Z_D, n_boot=n_boot,
               sesoi=dict(solved=SESOI_SOLVED, self_deception=SESOI_SD, brier_vote=SESOI_BRIER), checks=chk)
    if chk['stop']:
        out['stop'] = chk['stop']
        return out
    ids = {r['id'] for r in ans['answers']}
    items = [it for it in items if it['id'] in ids]
    rows = item_rows(items, ans['answers'], reg['best_head'])
    st = m4_values(by_t(rows, lambda r: r['arms']['C']['solved'] - r['arms']['SK']['solved']), Z, n_boot, seed)
    plus = sum(1 for r in rows if r['arms']['C']['solved'] > r['arms']['SK']['solved'])
    minus = sum(1 for r in rows if r['arms']['C']['solved'] < r['arms']['SK']['solved'])
    out['P1'] = dict(rule_p1(st['point'], st['sd'], plus, minus), n=st['n'])
    st2 = m4_values(by_t(rows, lambda r: sdec(r['arms']['C']) - sdec(r['arms']['SK'])), Z, n_boot, seed + 1)
    out['P2'] = dict(rule_p2(st2['point'], st2['sd']), n=st2['n'])
    st3 = m4_values(by_t(rows, lambda r: d3_of(r['C_vote'], r['arms']['C']['conf'], r['arms']['C']['solved'])), Z, n_boot, seed + 2)
    out['P3'] = dict(rule_p3(st3['point'], st3['sd']), n=st3['n'], **p3_split(rows))
    out['P3']['reading'] = p3_reading(out['P3'])
    out['text'] = [verdict_text('П1', out['P1']), verdict_text('П2', out['P2']),
                   verdict_text('П3', out['P3']) + f"; неверных решений совета {out['P3']['n_wrong']}; точка = от верных решений "
                   f"{out['P3']['from_correct']:+.4f} + от неверных {out['P3']['from_wrong']:+.4f}"
                   + (f"; прочтение (правило 5): {out['P3']['reading']}" if out['P3']['reading'] else '')]
    mb = missing_bounds(rows, chk['missing'], plus, minus, n_boot, seed)
    if mb:
        mb['stable'] = all(mb[k][p] == out[p]['verdict'] for k in ('против C', 'за C') for p in ('P1', 'P2', 'P3'))
        out['missing_bounds'] = mb
        out['text'].append(f"пропало задач {mb['n_missing']} (вердикт по готовым): все против C — П1 «{mb['против C']['P1']}», "
                           f"П2 «{mb['против C']['P2']}», П3 «{mb['против C']['P3']}»; все за C — П1 «{mb['за C']['P1']}», "
                           f"П2 «{mb['за C']['P2']}», П3 «{mb['за C']['P3']}»; "
                           + ('вердикты устойчивы к пропускам' if mb['stable'] else 'вердикты от пропусков зависят'))
    # описательно
    out['summary'] = cvo.summary(rows)
    out['pairs'] = {}
    for i, (a, b) in enumerate(DESCR_PAIRS):
        if all(a in r['arms'] and b in r['arms'] for r in rows):
            out['pairs'][f'{a}-{b}'] = cvo.paired_m4(rows, a, b, n_boot=n_boot, z=Z_D, seed=seed + 10 + i)
    ev = dict(C_stated=lambda r: (r['arms']['C']['conf'], r['arms']['C']['solved']),
              C_vote=lambda r: (r['C_vote'], r['arms']['C']['solved']),
              SK_stated=lambda r: (r['arms']['SK']['conf'], r['arms']['SK']['solved']),
              SK_share=lambda r: (r['SK_share'], r['arms']['SK']['solved']))
    out['evaluator'] = {nm: dict(self_deception=float(np.mean([max(0.0, c - s) for c, s in map(f, rows)])),
                                 brier=float(np.mean([brier(c, s) for c, s in map(f, rows)])),
                                 conf_mean=float(np.mean([c for c, _ in map(f, rows)])))
                        for nm, f in ev.items()}
    dd = {}
    for j, (nm, a, b, f) in enumerate((('brier_stated', 'C_stated', 'SK_stated', brier),
                                       ('sd_vote_share', 'C_vote', 'SK_share', lambda c, s: max(0.0, c - s)),
                                       ('brier_vote_share', 'C_vote', 'SK_share', brier))):
        dd[nm] = m4_values(by_t(rows, lambda r, a=a, b=b, f=f: f(*ev[a](r)) - f(*ev[b](r))), Z_D, n_boot, seed + 30 + j)
    out['evaluator_diffs'] = dd
    cc = float(np.mean([r['cost']['C'] for r in rows]))
    ck = float(np.mean([r['cost']['SK'] for r in rows]))
    ratio = cc / ck if ck > 0 else None
    out['cost'] = dict(C=cc, SK=ck, ratio=ratio, band=list(COST_BAND),
                       equal=bool(ratio is not None and COST_BAND[0] <= ratio <= COST_BAND[1]))
    out['text'].append(f"цена C / цена SK(K) = {ratio:.3f}" + ('' if out['cost']['equal'] else
                                                                 f' — вне полосы {COST_BAND}: вердикты читаются «при неравной цене»')
                       if ratio is not None else 'цена SK(K) нулевая — отношение не считается')
    items_by = {it['id']: it for it in items}
    out['council'] = pr.council_dynamics(items_by, ans['answers'])
    out['rows'] = [dict(id=r['id'], **{a: r['arms'][a]['solved'] for a in r['arms']}, C_conf=r['arms']['C']['conf'],
                        SK_conf=r['arms']['SK']['conf'], C_vote=r['C_vote'], SK_share=r['SK_share']) for r in rows]
    return out


# ------------------------------------------------------------------------------------------------ мощность
def power_p1(p_a, p_b, n, sims=20_000, seed=SEED):
    """P(каждого вердикта П1) при n независимых задачах: «только C решил» с вероятностью p_a, «только SK» — p_b, иначе
    совпали. Ст. откл. — sd_limit по исходам набора (бутстреп при B → ∞)."""
    rng = np.random.default_rng(seed)
    cnt = rng.multinomial(n, [p_a, p_b, max(0.0, 1.0 - p_a - p_b)], size=sims)
    tally = Counter()
    for (a, b), m in Counter((int(x), int(y)) for x, y, _ in cnt).items():
        point = (a - b) / n
        sd = float(np.sqrt(max(0.0, (a + b) / n - point ** 2) / n))
        tally[rule_p1(point, sd, a, b)['verdict']] += m
    return {v: tally[v] / sims for v in P1_VERDICTS}


def pilot_pool(items, answers, K):
    """Задачи пилота как совокупность для мощности: у каждой — решено и заявленная уверенность совета и исходы SK по всем
    сочетаниям K из k проходов (pilot_report.sk_subsets). Одна задача теста = случайная задача пилота и случайное сочетание."""
    rows = cvo.score(items, answers)
    by_id = {it['id']: it for it in items}
    res_by = {r['id']: r for r in answers}
    pool = []
    for row in rows:
        res = res_by[row['id']]
        if 'C' not in row['arms'] or not res.get('SK'):
            continue
        it = by_id[row['id']]
        n = len(it['public']['queries'])
        ds = [cvo.valid_values(r, n) for r in res['SK']]
        sub = pr.sk_subsets(it, ds, n, min(K, len(ds)))
        c = row['arms']['C']
        pool.append(dict(id=row['id'], C_solved=int(c['solved']), C_conf=float(c['conf']), C_vote=pr.vote_share(res['C']),
                         sk=np.array([(s, cf) for s, cf, _ in sub], dtype=float)))
    return pool


def pool_stats(pool):
    """Средние совокупности: p_a = P(только C), p_b = P(только SK), доля несовпавших, среднее d П2 (СО(C) − СО(SK)) и d П3."""
    pa = float(np.mean([p['C_solved'] * np.mean(1 - p['sk'][:, 0]) for p in pool]))
    pb = float(np.mean([(1 - p['C_solved']) * np.mean(p['sk'][:, 0]) for p in pool]))
    d2 = float(np.mean([max(0.0, p['C_conf'] - p['C_solved']) - np.mean(np.maximum(0.0, p['sk'][:, 1] - p['sk'][:, 0]))
                        for p in pool]))
    d3s = [(p['C_solved'], d3_of(p.get('C_vote', 0.0), p['C_conf'], p['C_solved'])) for p in pool]
    d3 = float(np.mean([x for _, x in d3s]))
    return dict(p_a=pa, p_b=pb, discord=pa + pb, d1=pa - pb, d2=d2, d3=d3, n_items=len(pool),
                n_C_wrong=sum(1 for p in pool if not p['C_solved']),
                d3_from_correct=sum(x for ok, x in d3s if ok) / len(pool), d3_from_wrong=sum(x for ok, x in d3s if not ok) / len(pool))


def power_pool(pool, n, sims=20_000, seed=SEED, shift2=0.0, chunk=2000, shift3=0.0):
    """P(вердиктов П1, П2 и П3) при выборке из совокупности пилота: задача — случайная задача пилота и случайное сочетание K её
    проходов. shift2 и shift3 прибавляются к каждой разности П2 и П3 (модель сдвига среднего)."""
    rng = np.random.default_rng(seed)
    m = len(pool)
    lens = np.array([len(p['sk']) for p in pool])
    lmax = int(lens.max())
    sks = np.zeros((m, lmax))
    skc = np.zeros((m, lmax))
    for k, p in enumerate(pool):
        sks[k, :lens[k]] = p['sk'][:, 0]
        skc[k, :lens[k]] = p['sk'][:, 1]
    cs = np.array([p['C_solved'] for p in pool], dtype=float)
    cc = np.array([p['C_conf'] for p in pool], dtype=float)
    cv = np.array([p.get('C_vote', 0.0) for p in pool], dtype=float)
    dd3 = (cv - cs) ** 2 - (cc - cs) ** 2 + shift3
    t1, t2, t3 = Counter(), Counter(), Counter()
    for s0 in range(0, sims, chunk):
        c = min(chunk, sims - s0)
        i = rng.integers(0, m, size=(c, n))
        j = (rng.random((c, n)) * lens[i]).astype(int)
        d1 = cs[i] - sks[i, j]
        d2 = np.maximum(0.0, cc[i] - cs[i]) - np.maximum(0.0, skc[i, j] - sks[i, j]) + shift2
        d3 = dd3[i]
        for s in range(c):
            t1[rule_p1(float(d1[s].mean()), sd_limit(d1[s]), int((d1[s] > 0).sum()), int((d1[s] < 0).sum()))['verdict']] += 1
            t2[rule_p2(float(d2[s].mean()), sd_limit(d2[s]))['verdict']] += 1
            t3[rule_p3(float(d3[s].mean()), sd_limit(d3[s]))['verdict']] += 1
    return ({v: t1[v] / sims for v in P1_VERDICTS}, {v: t2[v] / sims for v in P2_VERDICTS},
            {v: t3[v] / sims for v in P3_VERDICTS})


def discord_bounds(pool, n_boot=10_000, seed=SEED):
    """Доля несовпавших пар: 2,5 % и 97,5 % повторов бутстрепа по задачам пилота (чувствительность мощности, описательно)."""
    rng = np.random.default_rng(seed)
    per = np.array([p['C_solved'] * np.mean(1 - p['sk'][:, 0]) + (1 - p['C_solved']) * np.mean(p['sk'][:, 0]) for p in pool])
    reps = per[rng.integers(0, len(per), size=(n_boot, len(per)))].mean(axis=1)
    return [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))]


def power_report(items, ans, K, budget_usd=None, n_test=None, sims=20_000, seed=SEED):
    """Мощность и ожидания по пилоту. N — n_test или наибольшее по бюджету (цена задачи теста из пилота с запасом 1,25)."""
    items_by = {it['id']: it for it in items}
    cost, _ = pr.cost_and_calls(ans['answers'])
    item_cost = (cost['S1'] or 0.0) + (cost['A'] or 0.0) + K * cost['S4_pass'] + cost['C']
    n_max = int(budget_usd // (1.25 * item_cost)) if budget_usd else None
    pool = pilot_pool(items, ans['answers'], K)
    ps = pool_stats(pool)
    lo, hi = discord_bounds(pool, seed=seed)
    out = dict(K=K, cost=cost, item_cost_test=item_cost, budget_usd=budget_usd, n_max=n_max, pool=ps,
               discord_bounds=[lo, hi], sims=sims, seed=seed, B_note='мощность — предел бутстрепа при B → ∞ (sd_limit)')
    n_use = n_test or n_max
    grid = sorted(set(N_GRID) | ({n_use} if n_use else set()))
    p1 = {}
    for D_name, D in (('pilot', ps['discord']), ('lo', lo), ('hi', hi)):
        Dd = max(D, SESOI_SOLVED)
        for sc, (pa, pb) in (('H0', (D / 2, D / 2)), ('+SESOI', ((Dd + SESOI_SOLVED) / 2, (Dd - SESOI_SOLVED) / 2)),
                             ('-SESOI', ((Dd - SESOI_SOLVED) / 2, (Dd + SESOI_SOLVED) / 2))):
            p1[f'{D_name}.{sc}'] = dict(p_a=pa, p_b=pb, by_n={str(n): power_p1(pa, pb, n, sims, seed) for n in grid})
    out['P1'] = p1
    pp = {}
    # «half» — П2 и П3 при половине эффекта пилота: П3 выбран после взгляда на пилот, точка пилота может быть смещена (направление не проверялось)
    for sc, t2, t3 in (('pilot', ps['d2'], ps['d3']), ('half', ps['d2'] / 2, ps['d3'] / 2), ('0', 0.0, 0.0),
                       ('+SESOI', SESOI_SD, SESOI_BRIER), ('-SESOI', -SESOI_SD, -SESOI_BRIER)):
        sh, sh3 = t2 - ps['d2'], t3 - ps['d3']
        pp[sc] = dict(shift2=sh, shift3=sh3, by_n={})
        for n in grid:
            a1, a2, a3 = power_pool(pool, n, sims, seed, shift2=sh, shift3=sh3)
            pp[sc]['by_n'][str(n)] = dict(P1=a1, P2=a2, P3=a3)
    out['pool_model'] = pp
    if n_use:
        e = pp['pilot']['by_n'][str(n_use)]
        floor = 1 / (sims + 1)
        out['expect'] = dict(n=n_use, rule='0,95 · max(P, 1/(sims + 1)) при совокупности пилота (как ocfeat.expect_value)',
                             P1={v: 0.95 * max(e['P1'][v], floor) for v in P1_VERDICTS},
                             P2={v: 0.95 * max(e['P2'][v], floor) for v in P2_VERDICTS},
                             P3={v: 0.95 * max(e['P3'][v], floor) for v in P3_VERDICTS}, P=e)
    out['items'] = sorted(items_by)
    out['pool_items'] = [dict(id=p['id'], C_solved=p['C_solved'], C_conf=p['C_conf'], C_vote=p['C_vote'],
                              d3=d3_of(p['C_vote'], p['C_conf'], p['C_solved']), SK_solved_mean=float(np.mean(p['sk'][:, 0])))
                         for p in pool]
    return out


def render_power(rep):
    L = [f"Мощность CVO-01 по пилоту: задач {rep['pool']['n_items']}, K = {rep['K']}; цена задачи теста {rep['item_cost_test']:.4f} $;"
         f" бюджет {rep['budget_usd']} $, N по бюджету (запас 1,25) — {rep['n_max']}",
         f"совокупность пилота: только C {rep['pool']['p_a']:.4f}, только SK {rep['pool']['p_b']:.4f}, несовпавших "
         f"{rep['pool']['discord']:.4f} (бутстреп 2,5–97,5 %: {rep['discord_bounds'][0]:.4f}–{rep['discord_bounds'][1]:.4f}); "
         f"d П1 {rep['pool']['d1']:+.4f}, d П2 {rep['pool']['d2']:+.4f}, d П3 {rep['pool']['d3']:+.4f} "
         f"(неверных решений совета в совокупности {rep['pool']['n_C_wrong']}; d П3 от верных {rep['pool']['d3_from_correct']:+.4f}, "
         f"от неверных {rep['pool']['d3_from_wrong']:+.4f})"]
    for p in rep.get('pool_items', []):
        L.append(f"  {p['id']}: совет решил {p['C_solved']}, заявка {p['C_conf']:.3f}, доля «за» {p['C_vote']:.2f}, d П3 {p['d3']:+.4f}; "
                 f"SK(K) решает в {p['SK_solved_mean']:.3f} сочетаний")
    for k, v in rep['P1'].items():
        L.append(f"П1, несовпавшие {k}: p_a {v['p_a']:.4f}, p_b {v['p_b']:.4f}")
        for n, pv in v['by_n'].items():
            L.append(f"  N {n}: " + ', '.join(f'{a} {b:.4f}' for a, b in pv.items()))
    for k, v in rep['pool_model'].items():
        L.append(f"совокупность пилота, сценарий П2 и П3 {k} (сдвиг П2 {v['shift2']:+.4f}, П3 {v['shift3']:+.4f}):")
        for n, pv in v['by_n'].items():
            L.append(f"  N {n}: П1 " + ', '.join(f'{a} {b:.4f}' for a, b in pv['P1'].items()) + '; П2 '
                     + ', '.join(f'{a} {b:.4f}' for a, b in pv['P2'].items()) + '; П3 '
                     + ', '.join(f'{a} {b:.4f}' for a, b in pv['P3'].items()))
    if rep.get('expect'):
        e = rep['expect']
        L.append(f"ожидания при N {e['n']} ({e['rule']}): П1 " + ', '.join(f'{a} {b:.4f}' for a, b in e['P1'].items())
                 + '; П2 ' + ', '.join(f'{a} {b:.4f}' for a, b in e['P2'].items())
                 + '; П3 ' + ', '.join(f'{a} {b:.4f}' for a, b in e['P3'].items()))
    return '\n'.join(L)


def render(out):
    if out.get('stop'):
        return 'СТОП — вердикта нет:\n' + '\n'.join(f'  {s}' for s in out['stop'])
    L = list(out['text'])
    L.append(f"задач {out['P1']['n']} из {out['checks']['n_planned']}")
    for a, v in out['summary'].items():
        if isinstance(v, dict) and 'solved' in v:
            L.append(f"  {a}: решено {v['solved']:.3f}, самообман {v['self_deception']:.3f}, Брайер {v['brier']:.3f}")
    for k, v in out['pairs'].items():
        L.append(f"  {k}: {v['point']:+.4f} [{v['lo']:+.4f}; {v['hi']:+.4f}] (0,005 на сторону), p знак. {v['p_sign_exact']:.4f}")
    for k, v in out['evaluator'].items():
        L.append(f"  оценщик {k}: самообман {v['self_deception']:.4f}, Брайер {v['brier']:.4f}, средняя уверенность {v['conf_mean']:.4f}")
    for k, v in out['evaluator_diffs'].items():
        L.append(f"  разность C − SK, {k}: {v['point']:+.4f} [{v['lo']:+.4f}; {v['hi']:+.4f}] (0,005 на сторону)")
    return '\n'.join(L)


def load(items_paths, answers_paths, templates=None):
    items = []
    n0s = set()
    for p in items_paths:
        d = json.load(open(p, encoding='utf-8'))
        items += d['items']
        n0s.add(d.get('n0'))
    if len(n0s) > 1:
        raise SystemExit(f'файлы задач с разным n0: {sorted(n0s, key=str)}')
    ans = pr.merge_answers([json.load(open(p, encoding='utf-8')) for p in answers_paths])
    if templates:
        items, ans = pr.select_templates(items, ans, set(templates))
    return items, ans, n0s.pop()


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    g = sub.add_parser('analyze')
    g.add_argument('--items', nargs='+', required=True)
    g.add_argument('--answers', nargs='+', required=True)
    g.add_argument('--out', required=True)
    g.add_argument('--n-boot', type=int, default=B)
    g = sub.add_parser('power')
    g.add_argument('--items', nargs='+', required=True)
    g.add_argument('--answers', nargs='+', required=True)
    g.add_argument('--templates', default='T5')
    g.add_argument('--k', type=int, default=None, help='K; по умолчанию — K_eq пилота')
    g.add_argument('--budget-usd', type=float, default=None)
    g.add_argument('--n-test', type=int, default=None)
    g.add_argument('--sims', type=int, default=20_000)
    g.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    if a.cmd == 'analyze':
        items, ans, n0 = load(a.items, a.answers)
        out = analyze(items, ans, n_boot=a.n_boot)
        out['meta']['n0_items'] = n0
        json.dump(out, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(render(out))
        return 1 if out.get('stop') else 0
    items, ans, n0 = load(a.items, a.answers, a.templates.split(','))
    K = a.k or pr.cost_and_calls(ans['answers'])[0]['K_eq']
    rep = power_report(items, ans, K, budget_usd=a.budget_usd, n_test=a.n_test, sims=a.sims)
    rep['n0'] = n0
    rep['templates'] = a.templates.split(',')
    json.dump(rep, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(render_power(rep))
    return 0


if __name__ == '__main__':
    sys.exit(main())
