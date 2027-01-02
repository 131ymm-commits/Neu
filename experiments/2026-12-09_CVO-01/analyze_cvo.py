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
- Замок знаком для П2 и П3 (совет 90): направленный вердикт требует ещё точного двустороннего знакового теста по задачам с d ≠ 0,
  p ≤ 0,005 в ту же сторону (нули исключены и сосчитаны). Включается по REG['sign_lock']. Правило PREREG §6 (lock_decision: замок
  берётся, если сумма весов log₂(мощность / уровень) двух направлений с ним не меньше) на выводе cvo01_power4 взяло замок для П2
  равенством весов; отступление (PREREG §6, §8 п. 16; ERRORS № 375): замка нет ни у П2, ни у П3, вариант с замком — описательно.
- Ворота названия П3 (совет 90): d П3 = g1 + g2, g1 = Брайер(константа 1) − Брайер(заявка), g2 = Брайер(доля «за») −
  Брайер(константа 1). При «голосование лучше» утверждение «голосование различает неверные решения» — только если верх M4 g2 < 0;
  иначе текст «заявка совета ниже 1 на верных решениях», 0 бит (p3_reading).
- Правило чтения П2 (совет 90): «у C меньше» при средней заявке C ниже, чем у SK, и точке П1 ≤ 0 — «C осторожнее», 0 бит;
  зеркально «у C больше» при заявке выше и точке П1 ≥ 0 — «C смелее», 0 бит (p2_reading).
- Пропуски (совет 90): «cut» — задача не начата, её отсутствие от неё не зависит; остальные пропавшие (сбой API без переделки,
  предел трат внутри задачи, нет записи) — «отобранные по цене». Если их не меньше k* (число таких задач против вердикта, при
  котором он меняется), вес вердикта 0 бит (flip_k). Все пропуски — описательно, как раньше (missing_bounds).
- П3 и голоса (рецензия ae1c97020ef4884ed, п. 2): голосующие видят заявку совета c, а после «не принято» мозолистое тело
  видит голоса и пишет новую c. Поэтому сведения доли «за» о неверных решениях могут идти от c; в описательной таблице —
  первое голосование против заявки синтеза (по решению синтеза) и разбивка по пути решения.
Описательно (M4 при 0,005 на сторону): остальные пары ветвей, оценщик по голосованию совета и по согласию проходов, AUC,
разложение Брайера, константы, незнание, срезы без повторов и без сбоев голосов, цена — одна таблица descr (PREREG §5).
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
BASE_RATE_PILOT = 11 / 12                        # доля верных решений совета в 12 задачах пилота (power3.json, pool) — константа
NULLS = ('0', '0nz', 'swap')                     # модели нуля мощности: сдвиг всех d; сдвиг только d ≠ 0; смена знака d (обмен ветвей)
# Зёрна (SEED + …): П1 0, П2 1, П3 2, g2 3, g1 4, разность AUC 5, незнание 6, П2 с уверенностью SK по всем проходам 7,
# первое голосование против заявки синтеза 8, ворота названия П3 в мощности 9, пары 10–21, оценщик 30–32, срезы 40–43,
# все пропуски 50–55, пропуски по цене 56–61, модель предела трат 70–72.

# Константы регистрации: задаются по пилоту до PREREG (§6) и входят в её хеши. None — анализ не идёт (СТОП).
# parts, workers, est_item_usd, budget_left — разбиение теста на задания и пределы трат (make_jobs_cvo.py: предел части — цена её
# задач × 1,25); на вердикт не влияют. budget_left — остаток бюджета опыта на тест после этапа 2 пилота, уже без $0,3 запаса (SPEND.md).
# По пилоту (DESIGN §6, «Итог этапа 2»; gha_out/cvo01_pilot2/report_all.json, power.json): n0 12 — этап 1d; K = 6 — K_eq 5,969;
# B1 — b1_ranking[0]; N = 101 = 5,9995 // (1,25 · 0,0475106) — правило N; цена задачи 0,047511 — 0,0475106375 вверх до 10⁻⁶ $;
# 4 части по 2 потока — правило частей (повторов SDK и ответов 429 на этапе 2 не было); остаток $5,9995 — SPEND.md.
# sign_lock — замок знаком для П2 и П3. Правило lock_decision (PREREG §6, записано до прогона мощности) на выводе cvo01_power4
# брало замок для П2 по равенству 12,926 = 12,926 бит; правило слепо к цене замка (сдвиг ±SESOI двигает и нули, знаковый тест
# проходит сам), поэтому отступление: замка нет ни у П2, ни у П3 (PREREG §6, «Отступление»; §8 п. 16; ERRORS № 375). Вариант с
# замком печатается описательно, 0 бит (out['lock_alt']).
REG = dict(template='T5', n0=12, seeds=(100000, 100100), K=6, best_head='Левое (формалист)', model=cvo.MODEL_DEFAULT, effort='low',
           max_tokens=32000, rounds=1, arms=['S1', 'SK', 'C', 'A'], parts=4, workers=2, est_item_usd=0.047511,
           budget_left=5.9995, sign_lock=dict(P2=False, P3=False))


# ------------------------------------------------------------------------------------------------ статистика
_SIGN = {}


def sign_p(plus, minus):
    """Точный двусторонний знаковый тест (полная сумма биномиальных вероятностей) — тот же, что в pilot_report и cvo.paired_m4."""
    key = (int(plus), int(minus))
    if key not in _SIGN:
        _SIGN[key] = pr.sign_p(*key)
    return _SIGN[key]


def sign_counts(vals):
    """Знаки разностей: больше нуля, меньше нуля, ровно ноль (нули в знаковый тест не входят и считаются отдельно)."""
    v = np.asarray(vals, dtype=float)
    return int((v > 0).sum()), int((v < 0).sum()), int((v == 0).sum())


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


def _rule_dir(point, sd, sesoi, names, plus=None, minus=None, lock=False):
    """Общее правило П2 и П3: names = (вердикт при d < 0, вердикт при d > 0). С замком (lock) направленный вердикт требует ещё
    точного двустороннего знакового теста по задачам с d ≠ 0, p ≤ 0,005 в ту же сторону (как у П1)."""
    lo, hi = point - Z * sd, point + Z * sd
    inside = bool(-sesoi < lo and hi < sesoi)
    p = sign_p(plus, minus) if lock else None
    if hi < 0 and (not lock or (minus > plus and p <= ALPHA_SIGN)):
        v = names[0]
    elif lo > 0 and (not lock or (plus > minus and p <= ALPHA_SIGN)):
        v = names[1]
    elif inside:
        v = 'в пределах SESOI'
    else:
        v = 'не решено'
    out = dict(verdict=v, point=point, sd=sd, m4=[lo, hi], inside_sesoi=inside, sign_lock=bool(lock))
    if lock:
        out.update(plus=int(plus), minus=int(minus), sign_p=p)
    return out


def rule_p2(point, sd, plus=None, minus=None, lock=False):
    return _rule_dir(point, sd, SESOI_SD, ('у C меньше', 'у C больше'), plus, minus, lock)


def rule_p3(point, sd, plus=None, minus=None, lock=False):
    """П3 (после пилота): Брайер доли «за» на последнем голосовании минус Брайер заявленной уверенности того же решения совета."""
    return _rule_dir(point, sd, SESOI_BRIER, ('голосование лучше', 'голосование хуже'), plus, minus, lock)


def d3_of(vote, conf, solved):
    """Разность П3 на задаче: (доля «за» − решено)² − (заявленная уверенность − решено)²."""
    return brier(vote, solved) - brier(conf, solved)


def g1_of(conf, solved, valid=1):
    """Брайер константы минус Брайер заявки: < 0 — константа лучше заявки (заявка ниже 1 на верных решениях). Константа — 1 при
    решении совета и 0 без решения (там и заявка 0, и доля «за» 0: оценивать нечего; иначе задача без решения давала бы g1 = +1,
    g2 = −1 в пользу ворот — ошибка, найденная 10.12.2026, ERRORS № 374)."""
    return brier(1.0 if valid else 0.0, solved) - brier(conf, solved)


def g2_of(vote, solved, valid=1):
    """Брайер доли «за» минус Брайер константы (1 при решении совета, 0 без решения): < 0 — голосование лучше константы (на
    неверных решениях доля «за» ниже 1 сильнее, чем на верных); d П3 = g1 + g2 на каждой задаче."""
    return brier(vote, solved) - brier(1.0 if valid else 0.0, solved)


def p3_split(rows):
    """Описательно: точка П3 = вклад верных решений совета + вклад неверных + вклад задач без решения совета (разность там 0:
    заявка 0 и доля «за» 0) — суммы разностей / N. Неверные — только среди задач, где совет дал решение (рецензия, п. 5)."""
    n = len(rows)
    d = [(int(r['arms']['C'].get('valid', 1)), bool(r['arms']['C']['solved']),
          d3_of(r['C_vote'], r['arms']['C']['conf'], r['arms']['C']['solved'])) for r in rows]
    return dict(n_wrong=sum(1 for v, ok, _ in d if v and not ok), n_no_answer=sum(1 for v, _, _ in d if not v),
                from_correct=sum(x for v, ok, x in d if ok) / n if n else 0.0,
                from_wrong=sum(x for v, ok, x in d if v and not ok) / n if n else 0.0,
                from_no_answer=sum(x for v, _, x in d if not v) / n if n else 0.0)


def p3_reading(p3, gate):
    """Ворота названия П3 (совет 90; PREREG §5, правило чтения 5): при «голосование лучше» утверждение о различении — только если
    голосование лучше константы 1 (верх M4 g2 < 0). Возвращает (текст реестра, вес идёт: да / нет) или None для прочих вердиктов."""
    if p3['verdict'] != 'голосование лучше':
        return None
    if gate['hi'] < 0:
        return ('голосование несёт сведения о неверных решениях совета: Брайер доли «за» ниже, чем у заявки совета, и ниже, '
                'чем у константы 1', True)
    return ('Брайер доли «за» ниже, чем у заявки совета; что голосование различает неверные решения, не показано (верх M4 '
            f'«голосование − константа 1» {gate["hi"]:+.4f} ≥ 0): разность дают заявки совета ниже 1 на верных решениях; 0 бит', False)


def p2_reading(p2, p1_point, conf_c, conf_sk):
    """Правило чтения П2 (совет 90; PREREG §5, правило чтения 6): самообман можно уменьшить одной заявкой пониже. «у C меньше»
    при средней заявке C ниже, чем у SK, и точке П1 ≤ 0 — «C осторожнее»; зеркально «у C больше» при заявке выше и точке
    П1 ≥ 0 — «C смелее». В обоих случаях вывод о самообмане — 0 бит. Возвращает текст или None."""
    if p2['verdict'] == 'у C меньше' and conf_c < conf_sk and p1_point <= 0:
        return (f'C осторожнее: средняя заявка {conf_c:.3f} ниже, чем у SK ({conf_sk:.3f}), при точке П1 {p1_point:+.4f} ≤ 0; '
                'самообман меньше за счёт заявки — 0 бит')
    if p2['verdict'] == 'у C больше' and conf_c > conf_sk and p1_point >= 0:
        return (f'C смелее: средняя заявка {conf_c:.3f} выше, чем у SK ({conf_sk:.3f}), при точке П1 {p1_point:+.4f} ≥ 0; '
                'самообман больше за счёт заявки — 0 бит')
    return None


def verdict_text(rule, r):
    """Строка вывода: вердикт, точка, M4 при 0,0025 на сторону; у П1 — несовпавшие пары и p знакового теста; у П2 и П3 с замком —
    знаки разностей и p знакового теста."""
    s = f"{rule}: «{r['verdict']}» — точка {r['point']:+.4f}, M4 (0,0025 на сторону) [{r['m4'][0]:+.4f}; {r['m4'][1]:+.4f}]"
    if 'only_C' in r:
        s += f"; только C {r['only_C']}, только SK {r['only_SK']}, знаковый тест p = {r['sign_p']:.5f}"
    elif r.get('sign_lock'):
        s += f"; замок знаком: d > 0 у {r['plus']}, d < 0 у {r['minus']}, нулей {r.get('zero', 0)}, знаковый тест p = {r['sign_p']:.5f}"
    if r['verdict'] in ('C больше', 'C меньше', 'у C меньше', 'у C больше', 'голосование лучше', 'голосование хуже') and r['inside_sesoi']:
        s += '; интервал внутри ±SESOI: эффект меньше SESOI'
    return s


# ------------------------------------------------------------------------------------------------ задачи
def sdec(a):
    """Самообман ветви на задаче: max(0, уверенность − решено) по счёту cvo.judge (нет ответа — уверенность 0)."""
    return max(0.0, float(a['conf']) - float(a['solved']))


def brier(conf, solved):
    return (float(conf) - float(solved)) ** 2


def vote_shares(c):
    """Доли «за» по всем голосованиям совета, как pilot_report.vote_share (делитель — 4 роли: сбой голоса — не «за»)."""
    return [sum(1 for v in vs.values() if v.get('ok') and v['data'].get('vote') == 'за') / len(cvo.HEADS) for vs in c.get('votes', [])]


def item_rows(items, answers, best_head):
    """Счёт cvo.score и к нему оценщики у ответа: доля согласных проходов SK (cvo.agg_point) и доля «за» на последнем
    голосовании совета (pilot_report.vote_share). Столбцы совета 90 (описательно): доля «за» на первом голосовании и среднее по
    голосованиям, число сбоев голосов, средняя заявка всех годных проходов SK, разногласие ролей в раунде 1."""
    rows = cvo.score(items, answers, best_head=best_head)
    by_id = {it['id']: it for it in items}
    res_by = {r['id']: r for r in answers}
    for row in rows:
        res = res_by[row['id']]
        n = len(by_id[row['id']]['public']['queries'])
        ds = [cvo.valid_values(r, n) for r in res.get('SK', [])]
        sk = cvo.agg_point(ds, n)
        good = [d for d in ds if d]
        row['SK_share'] = float(sk['share']) if sk else 0.0
        row['SK_conf_all'] = float(np.mean([d['confidence'] for d in good])) if good else 0.0
        c = res.get('C') or {}
        row['C_vote'] = pr.vote_share(c) if c else 0.0
        sh = vote_shares(c)
        row['C_vote_first'] = sh[0] if sh else 0.0
        row['C_vote_mean'] = float(np.mean(sh)) if sh else 0.0
        row['n_votings'] = len(sh)
        row['n_vote_fail'] = sum(1 for vs in c.get('votes', []) for v in vs.values() if not v.get('ok'))
        r1 = [cvo.valid_values(c['r1'][h], n) for h in cvo.HEADS] if c.get('r1') else []
        r1v = [tuple(d['values']) for d in r1 if d]
        row['r1_disagree'] = int(len(set(r1v)) > 1 or len(r1v) < len(r1))
    return rows


def by_t(rows, f):
    out = {}
    for r in rows:
        out.setdefault(r['T'], []).append(float(f(r)))
    return out


def check_inputs(items, ans, reg):
    """СТОП (вердикта нет): регистрация не задана, задачи не те, настройка ответов не та, проходов SK не K, нет ветви."""
    stop = [f'в регистрации не задано {k}' for k in ('n0', 'seeds', 'K', 'best_head', 'sign_lock') if reg.get(k) is None]
    if ans.get('stub'):
        stop.append('ответы заглушки')      # замок проверяется и до регистрации (сухой прогон cvo01_test_dry)
    if any(x.startswith('в регистрации не задано') for x in stop):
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


F1 = lambda r: r['arms']['C']['solved'] - r['arms']['SK']['solved']  # noqa: E731
F2 = lambda r: sdec(r['arms']['C']) - sdec(r['arms']['SK'])  # noqa: E731
F3 = lambda r: d3_of(r['C_vote'], r['arms']['C']['conf'], r['arms']['C']['solved'])  # noqa: E731


def verdicts_filled(rows, missing, fill1, fill23, lock, n_boot, seeds):
    """Вердикты П1, П2 и П3, если пропавшие задачи заполнены значениями fill1 (П1) и fill23 (П2 и П3); замок — как в основном
    разборе (lock = REG['sign_lock']). Знаки заполненных задач входят в знаковые тесты."""
    k = len(missing)
    vals1 = [F1(r) for r in rows] + [fill1] * k
    p1, m1, _ = sign_counts(vals1)
    s1 = m4_values(with_missing(by_t(rows, F1), missing, fill1), Z, n_boot, seeds[0])
    r1 = rule_p1(s1['point'], s1['sd'], p1, m1)
    out = dict(P1=r1)
    for nm, f, rule, sd_seed in (('P2', F2, rule_p2, seeds[1]), ('P3', F3, rule_p3, seeds[2])):
        vals = [f(r) for r in rows] + [fill23] * k
        pl, mi, _ = sign_counts(vals)
        s = m4_values(with_missing(by_t(rows, f), missing, fill23), Z, n_boot, sd_seed)
        out[nm] = rule(s['point'], s['sd'], pl, mi, lock=bool(lock[nm]))
    return out


def missing_bounds(rows, missing, lock, n_boot=B, seed=SEED, seeds_base=50):
    """Крайние случаи пропусков: все пропавшие задачи — против совета (C не решил, SK решил; самообман C больше на 1; Брайер
    голосования хуже на 1) или за совет (зеркально). «Устойчив» — оба крайних случая дают вердикт основного разбора.
    Описательно, вердикт и вес не меняет (зёрна 50–55); к весу идёт flip_k по пропускам, отобранным по цене."""
    if not missing:
        return None
    res = {}
    for j, (nm, v1, v2) in enumerate((('против C', -1.0, 1.0), ('за C', 1.0, -1.0))):
        vs = verdicts_filled(rows, missing, v1, v2, lock, n_boot, (seed + seeds_base + j, seed + seeds_base + 2 + j,
                                                                   seed + seeds_base + 4 + j))
        res[nm] = {}
        for p in ('P1', 'P2', 'P3'):
            res[nm].update({p: vs[p]['verdict'], f'{p}_point': vs[p]['point'], f'{p}_m4': vs[p]['m4']})
    return dict(n_missing=len(missing), **res)


TOWARD_C = {'C больше': 'против C', 'у C меньше': 'против C', 'голосование лучше': 'против C',
            'C меньше': 'за C', 'у C больше': 'за C', 'голосование хуже': 'за C'}


def flip_k(rows, main, lock, k_max, n_boot=B, seed=SEED):
    """k* для каждого правила: наименьшее число задач, заполненных против вердикта (вердикт за C — заполнение «против C», и
    наоборот; у «в пределах SESOI» — меньшее из двух сторон), при котором вердикт меняется. «не решено» — None; не меняется
    до k_max — f'> {k_max}'. Зёрна 56–61 (сторона «против C» — чётные, «за C» — нечётные)."""
    out, need = {}, {}
    for p in ('P1', 'P2', 'P3'):
        v = main[p]['verdict']
        if v == 'не решено':
            out[p] = None
        else:
            need[p] = [TOWARD_C[v]] if v in TOWARD_C else ['против C', 'за C']
    for side in ('против C', 'за C'):
        todo = [p for p, ss in need.items() if side in ss]
        j0 = 0 if side == 'против C' else 1
        v1, v2 = (-1.0, 1.0) if side == 'против C' else (1.0, -1.0)
        for k in range(1, k_max + 1):
            if not todo:
                break
            miss = [f'{rows[0]["T"]}-фикт{i}' for i in range(k)]
            vs = verdicts_filled(rows, miss, v1, v2, lock, n_boot, (seed + 56 + j0, seed + 58 + j0, seed + 60 + j0))
            for p in list(todo):
                if vs[p]['verdict'] != main[p]['verdict']:
                    out[p] = k if not isinstance(out.get(p), int) else min(out[p], k)
                    todo.remove(p)
    for p in need:
        if not isinstance(out.get(p), int):
            out[p] = f'> {k_max}'
    return out


# ------------------------------------------------------------------------------------------------ описательные меры
def ranks_avg(x):
    """Ранги с 1, у равных — средний ранг."""
    x = np.asarray(x, dtype=float)
    u, inv, cnt = np.unique(x, return_inverse=True, return_counts=True)
    start = np.concatenate(([0], np.cumsum(cnt)[:-1]))
    return (start + (cnt + 1) / 2.0)[inv]


def auc(scores, labels):
    """AUC (Манн — Уитни): P(оценка верного решения > оценки неверного) + ½·P(равны). Нет верных или неверных — None."""
    s = np.asarray(scores, dtype=float)
    y = np.asarray(labels, dtype=int)
    n1, n0 = int(y.sum()), int(len(y) - y.sum())
    if n1 == 0 or n0 == 0:
        return None
    r = ranks_avg(s)
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2.0) / (n1 * n0))


def auc_diff_m4(a, b, y, z, n_boot=B, seed=SEED):
    """Разность AUC двух оценщиков на одних задачах (a − b) и M4: точка ± z·ст. откл. повторов бутстрепа по задачам. Повторы без
    верных или без неверных решений пропускаются и считаются."""
    a, b, y = np.asarray(a, float), np.asarray(b, float), np.asarray(y, int)
    pa, pb = auc(a, y), auc(b, y)
    if pa is None or pb is None:
        return None
    rng = np.random.default_rng(seed)
    reps, skipped = [], 0
    n = len(y)
    for _ in range(n_boot):
        idx = rng.integers(0, n, n)
        ra, rb = auc(a[idx], y[idx]), auc(b[idx], y[idx])
        if ra is None or rb is None:
            skipped += 1
            continue
        reps.append(ra - rb)
    sd = float(np.std(reps, ddof=1)) if len(reps) > 1 else float('nan')
    pt = pa - pb
    return dict(auc_a=pa, auc_b=pb, point=pt, sd=sd, lo=pt - z * sd, hi=pt + z * sd, skipped=skipped)


def murphy(f, o, bins=None):
    """Разложение Брайера (Мёрфи): Брайер = надёжность − разрешение + неопределённость. bins None — по различным значениям
    прогноза (точно); иначе — по bins равным отрезкам [0; 1] (внутрибиновый разброс не входит — приближённо)."""
    f, o = np.asarray(f, float), np.asarray(o, float)
    n = len(f)
    if n == 0:
        return None
    key = f if bins is None else np.minimum((f * bins).astype(int), bins - 1)
    ob = float(o.mean())
    rel = res = 0.0
    for k in np.unique(key):
        m = key == k
        rel += m.sum() * (f[m].mean() - o[m].mean()) ** 2
        res += m.sum() * (o[m].mean() - ob) ** 2
    return dict(brier=float(np.mean((f - o) ** 2)), reliability=rel / n, resolution=res / n, uncertainty=ob * (1 - ob),
                bins='значения' if bins is None else bins)


def descr_table(rows, ans, n_boot=B, seed=SEED):
    """Описательная таблица совета 90 (одна, заданная до данных; M4 при 0,005 на сторону): незнание и заявки, П2 с уверенностью SK
    по всем проходам, AUC оценщиков и разность AUC голосования и заявки, разложение Брайера, константы, срезы без повторов задач
    и без сбоев голосов, разногласие ролей в раунде 1, цена отброшенных задач по ветвям."""
    cs = [r['arms']['C']['solved'] for r in rows]
    cvalid = [int(r['arms']['C'].get('valid', 1)) for r in rows]
    d = dict(n=len(rows), n_C_wrong=int(sum(1 for v, s in zip(cvalid, cs) if v and not s)), n_C_no_answer=int(len(rows) - sum(cvalid)))
    ign = lambda a: max(0.0, float(a['solved']) - float(a['conf']))  # noqa: E731
    d['ignorance'] = dict(C=float(np.mean([ign(r['arms']['C']) for r in rows])), SK=float(np.mean([ign(r['arms']['SK']) for r in rows])),
                          diff=m4_values(by_t(rows, lambda r: ign(r['arms']['C']) - ign(r['arms']['SK'])), Z_D, n_boot, seed + 6))
    d['conf_mean'] = dict(C=float(np.mean([r['arms']['C']['conf'] for r in rows])), SK=float(np.mean([r['arms']['SK']['conf'] for r in rows])),
                          SK_all_passes=float(np.mean([r['SK_conf_all'] for r in rows])))
    d['P2_SK_conf_all_passes'] = m4_values(by_t(rows, lambda r: sdec(r['arms']['C']) - max(0.0, r['SK_conf_all'] - r['arms']['SK']['solved'])),
                                           Z_D, n_boot, seed + 7)
    ev = dict(C_stated=([r['arms']['C']['conf'] for r in rows], cs), C_vote=([r['C_vote'] for r in rows], cs),
              C_vote_mean=([r['C_vote_mean'] for r in rows], cs),
              C_vote_first=([r['C_vote_first'] for r in rows], [r['arms']['C_synth']['solved'] if 'C_synth' in r['arms'] else 0 for r in rows]),
              SK_stated=([r['arms']['SK']['conf'] for r in rows], [r['arms']['SK']['solved'] for r in rows]),
              SK_share=([r['SK_share'] for r in rows], [r['arms']['SK']['solved'] for r in rows]))
    d['auc'] = {k: auc(s, y) for k, (s, y) in ev.items()}
    d['auc_vote_minus_stated'] = auc_diff_m4(ev['C_vote'][0], ev['C_stated'][0], cs, Z_D, n_boot, seed + 5)
    # первое голосование против заявки синтеза — по решению синтеза, до всякой обратной связи голосов на заявку (рецензия, п. 2);
    # только задачи, где синтез дал решение
    syn = [r for r in rows if r['arms'].get('C_synth', {}).get('valid')]
    ys = [r['arms']['C_synth']['solved'] for r in syn]
    d['n_synth'] = len(syn)
    d['n_synth_wrong'] = int(len(syn) - sum(ys))
    d['auc']['C_synth_stated'] = auc([r['arms']['C_synth']['conf'] for r in syn], ys)
    d['auc_first_vote_minus_synth_stated'] = auc_diff_m4([r['C_vote_first'] for r in syn], [r['arms']['C_synth']['conf'] for r in syn],
                                                         ys, Z_D, n_boot, seed + 8)
    d['first_vote_note'] = ('мощности нет: неверных решений синтеза меньше 10' if d['n_synth_wrong'] < 10 else '')
    # путь решения: принято на первом голосовании / принято после переписываний / не принято (или сбой) — счёт и точка П3
    path = {}
    for r in rows:
        st = r.get('C_status') or ''
        k = ('принято с первого голосования' if st.startswith('принято') and r['n_votings'] == 1 else
             'принято после переписываний' if st.startswith('принято') else 'не принято или сбой')
        path.setdefault(k, []).append(r)
    d['path'] = {k: dict(n=len(rs), n_wrong=int(sum(1 for r in rs if r['arms']['C'].get('valid', 1) and not r['arms']['C']['solved'])),
                         P3_point=float(np.mean([F3(r) for r in rs])), conf_mean=float(np.mean([r['arms']['C']['conf'] for r in rs])),
                         vote_mean=float(np.mean([r['C_vote'] for r in rs]))) for k, rs in path.items()}
    d['murphy'] = dict(C_vote=murphy(*ev['C_vote']), C_stated=murphy(*ev['C_stated'], bins=10))
    # константы — при решении совета; без решения — 0 (как в g1 и g2)
    d['const_brier'] = {'1': float(np.mean([brier(1.0 * v, s) for v, s in zip(cvalid, cs)])),
                        f'{BASE_RATE_PILOT:.3f} (пилот)': float(np.mean([brier(BASE_RATE_PILOT * v, s) for v, s in zip(cvalid, cs)]))}
    # обе суммы g2 (совет 90, запуск 2, Г.1): по верным решениям Σ(1 − v)², по неверным Σ(v² − 1); без решения — 0; / N
    g2s = [(v, s, g2_of(r['C_vote'], s, v)) for r, v, s in zip(rows, cvalid, cs)]
    d['g2_split'] = dict(from_correct=sum(x for v, s, x in g2s if v and s) / len(rows) if rows else 0.0,
                         from_wrong=sum(x for v, s, x in g2s if v and not s) / len(rows) if rows else 0.0)
    keep = [r for r in rows if r.get('n_attempts', 1) == 1]
    nov = [r for r in rows if r['n_vote_fail'] == 0]
    d['slices'] = dict(n_no_repeat=len(keep), n_no_vote_fail=len(nov))
    for j, (nm, f, rs) in enumerate((('P1_no_repeat', F1, keep), ('P2_no_repeat', F2, keep), ('P3_no_repeat', F3, keep),
                                     ('P3_no_vote_fail', F3, nov))):
        d['slices'][nm] = m4_values(by_t(rs, f), Z_D, n_boot, seed + 40 + j) if rs else None
    d['r1_disagree_share'] = float(np.mean([r['r1_disagree'] for r in rows]))
    d['n_vote_fail_total'] = int(sum(r['n_vote_fail'] for r in rows))
    by_arm = Counter()
    for x in ans.get('discarded', []):
        for a, c in (x.get('cost_by_arm') or {}).items():
            by_arm[a] += float(c)
    d['discarded_cost_by_arm'] = dict(by_arm)
    d['discarded_cost_total'] = float(sum(float(x.get('cost') or 0.0) for x in ans.get('discarded', [])))
    return d


def render_descr(d):
    f = lambda m: f"{m['point']:+.4f} [{m['lo']:+.4f}; {m['hi']:+.4f}]" if m else '—'  # noqa: E731
    a = d['auc']
    L = ['описательно (одна таблица PREREG §5; M4 при 0,005 на сторону):',
         f"  незнание: C {d['ignorance']['C']:.4f}, SK {d['ignorance']['SK']:.4f}, разность C − SK {f(d['ignorance']['diff'])}",
         f"  средняя заявка: C {d['conf_mean']['C']:.4f}, SK {d['conf_mean']['SK']:.4f}, SK по всем проходам {d['conf_mean']['SK_all_passes']:.4f}; "
         f"П2 с уверенностью SK по всем проходам {f(d['P2_SK_conf_all_passes'])}",
         '  AUC: ' + ', '.join(f"{k} {('—' if v is None else f'{v:.3f}')}" for k, v in a.items())
         + f"; голосование − заявка {f(d['auc_vote_minus_stated'])}"
         + (f" (пропущено повторов {d['auc_vote_minus_stated']['skipped']})" if d['auc_vote_minus_stated'] else ''),
         f"  неверных решений совета {d['n_C_wrong']} (без решения совета {d['n_C_no_answer']}), неверных решений синтеза "
         f"{d['n_synth_wrong']} из {d['n_synth']}" + (f" — {d['first_vote_note']}" if d['first_vote_note'] else ''),
         f"  первое голосование − заявка синтеза (AUC, по решению синтеза): {f(d['auc_first_vote_minus_synth_stated'])}"]
    for k, v in d['path'].items():
        L.append(f"  {k}: задач {v['n']}, неверных {v['n_wrong']}, точка П3 {v['P3_point']:+.4f}, средняя заявка {v['conf_mean']:.3f}, "
                 f"средняя доля «за» {v['vote_mean']:.3f}")
    for k, m in d['murphy'].items():
        if m:
            L.append(f"  Брайер {k}: {m['brier']:.4f} = надёжность {m['reliability']:.4f} − разрешение {m['resolution']:.4f} + "
                     f"неопределённость {m['uncertainty']:.4f} (бины: {m['bins']})")
    L.append('  константы (при решении совета; без решения — 0): ' + ', '.join(f'Брайер константы {k} {v:.4f}' for k, v in d['const_brier'].items())
             + f"; g2 (голосование − константа 1) по верным решениям {d['g2_split']['from_correct']:+.4f}, по неверным "
             f"{d['g2_split']['from_wrong']:+.4f}")
    s = d['slices']
    L.append(f"  без повторов задач ({s['n_no_repeat']}): П1 {f(s['P1_no_repeat'])}, П2 {f(s['P2_no_repeat'])}, П3 {f(s['P3_no_repeat'])}; "
             f"П3 без сбоев голосов ({s['n_no_vote_fail']}): {f(s['P3_no_vote_fail'])}")
    L.append(f"  разногласие ролей в раунде 1: {d['r1_disagree_share']:.3f}; сбоев голосов {d['n_vote_fail_total']}; отброшено задач на "
             f"{d['discarded_cost_total']:.4f} $, по ветвям {d['discarded_cost_by_arm']}")
    return L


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
    lock = reg['sign_lock']
    disc = Counter(x['id'] for x in ans.get('discarded', []))
    for r in rows:
        r['n_attempts'] = 1 + disc.get(r['id'], 0)
    zero_bits = {'P1': [], 'P2': [], 'P3': []}
    st = m4_values(by_t(rows, F1), Z, n_boot, seed)
    plus, minus, _ = sign_counts([F1(r) for r in rows])
    out['P1'] = dict(rule_p1(st['point'], st['sd'], plus, minus), n=st['n'])
    st2 = m4_values(by_t(rows, F2), Z, n_boot, seed + 1)
    p2p, p2m, p2z = sign_counts([F2(r) for r in rows])
    out['P2'] = dict(rule_p2(st2['point'], st2['sd'], p2p, p2m, lock=bool(lock['P2'])), n=st2['n'], zero=p2z)
    conf_c = float(np.mean([r['arms']['C']['conf'] for r in rows]))
    conf_sk = float(np.mean([r['arms']['SK']['conf'] for r in rows]))
    out['P2']['reading'] = p2_reading(out['P2'], out['P1']['point'], conf_c, conf_sk)
    if out['P2']['reading']:
        zero_bits['P2'].append('правило чтения 6: ' + out['P2']['reading'].split(':')[0])
    st3 = m4_values(by_t(rows, F3), Z, n_boot, seed + 2)
    p3p, p3m, p3z = sign_counts([F3(r) for r in rows])
    out['P3'] = dict(rule_p3(st3['point'], st3['sd'], p3p, p3m, lock=bool(lock['P3'])), n=st3['n'], zero=p3z, **p3_split(rows))
    g2 = m4_values(by_t(rows, lambda r: g2_of(r['C_vote'], r['arms']['C']['solved'], r['arms']['C'].get('valid', 1))), Z, n_boot,
                   seed + 3)
    g1 = m4_values(by_t(rows, lambda r: g1_of(r['arms']['C']['conf'], r['arms']['C']['solved'], r['arms']['C'].get('valid', 1))), Z,
                   n_boot, seed + 4)
    out['P3'].update(g1=g1, g2=g2)
    rd = p3_reading(out['P3'], g2)
    out['P3']['reading'] = rd[0] if rd else None
    if rd and not rd[1]:
        zero_bits['P3'].append('ворота названия П3 не пройдены: голосование не лучше константы 1')
    out['text'] = [verdict_text('П1', out['P1']),
                   verdict_text('П2', out['P2']) + (f"; прочтение (правило 6): {out['P2']['reading']}" if out['P2']['reading'] else ''),
                   verdict_text('П3', out['P3']) + f"; неверных решений совета {out['P3']['n_wrong']}, без решения "
                   f"{out['P3']['n_no_answer']}; точка = от верных решений {out['P3']['from_correct']:+.4f} + от неверных "
                   f"{out['P3']['from_wrong']:+.4f} + от задач без решения {out['P3']['from_no_answer']:+.4f}; g1 (константа 1 − заявка) "
                   f"{g1['point']:+.4f} [{g1['lo']:+.4f}; {g1['hi']:+.4f}], g2 (голосование − константа 1) {g2['point']:+.4f} "
                   f"[{g2['lo']:+.4f}; {g2['hi']:+.4f}] (0,0025 на сторону)"
                   + (f"; прочтение (правило 5): {out['P3']['reading']}" if out['P3']['reading'] else '')]
    # пропуски (совет 90): не начатые (cut) — без связи с задачей; остальные — отобранные по цене (к весу через k*)
    missing = chk['missing']
    cut_ids = {x['id'] for x in ans.get('cut', [])}
    by_cost = [m for m in missing if m in disc or m not in cut_ids]
    not_started = [m for m in missing if m in cut_ids and m not in disc]
    out['missing'] = dict(n=len(missing), not_started=not_started, by_cost=by_cost,
                          discarded=[dict(id=x['id'], reason=x.get('reason', 'сбой API'), api_errors=x.get('api_errors'),
                                          cost=x.get('cost')) for x in ans.get('discarded', [])])
    mb = missing_bounds(rows, missing, lock, n_boot, seed)
    if mb:
        mb['stable'] = all(mb[k][p] == out[p]['verdict'] for k in ('против C', 'за C') for p in ('P1', 'P2', 'P3'))
        out['missing_bounds'] = mb
        out['text'].append(f"пропало задач {mb['n_missing']} (не начато {len(not_started)}, отобрано по цене {len(by_cost)}; вердикт по "
                           f"готовым): все против C — П1 «{mb['против C']['P1']}», П2 «{mb['против C']['P2']}», П3 "
                           f"«{mb['против C']['P3']}»; все за C — П1 «{mb['за C']['P1']}», П2 «{mb['за C']['P2']}», П3 "
                           f"«{mb['за C']['P3']}»; " + ('вердикты устойчивы к пропускам' if mb['stable'] else 'вердикты от пропусков зависят'))
    if by_cost:
        kk = flip_k(rows, out, lock, max(10, len(by_cost)), n_boot, seed)
        out['flip_k'] = kk
        for p in ('P1', 'P2', 'P3'):
            if isinstance(kk[p], int) and len(by_cost) >= kk[p]:
                zero_bits[p].append(f'пропусков, отобранных по цене, {len(by_cost)} ≥ k* = {kk[p]}')
        out['text'].append(f"k* (задач против вердикта до его смены): П1 {kk['P1']}, П2 {kk['P2']}, П3 {kk['P3']}; отобранных по цене "
                           f"пропусков {len(by_cost)}")
    # описательно, 0 бит: П2 и П3 при другом положении замка знаком (отступление от lock_decision, PREREG §6)
    out['lock_alt'] = dict(P2=rule_p2(st2['point'], st2['sd'], p2p, p2m, lock=not lock['P2']),
                           P3=rule_p3(st3['point'], st3['sd'], p3p, p3m, lock=not lock['P3']))
    out['text'].append('описательно, 0 бит — другое положение замка знаком: ' + '; '.join(
        verdict_text(p.replace('P', 'П'), r) + (' (с замком)' if r['sign_lock'] else ' (без замка)') for p, r in out['lock_alt'].items()))
    out['zero_bits'] = zero_bits
    for p, why in zero_bits.items():
        if why:
            out['text'].append(f"{p.replace('P', 'П')}: вес 0 бит — " + '; '.join(why))
    # описательно
    out['descr'] = descr_table(rows, ans, n_boot, seed)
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
                        SK_conf=r['arms']['SK']['conf'], SK_conf_all=r['SK_conf_all'], C_vote=r['C_vote'], C_vote_first=r['C_vote_first'],
                        C_vote_mean=r['C_vote_mean'], n_votings=r['n_votings'], n_vote_fail=r['n_vote_fail'], n_attempts=r['n_attempts'],
                        r1_disagree=r['r1_disagree'], SK_share=r['SK_share']) for r in rows]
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
                         C_valid=int(c.get('valid', 1)), sk=np.array([(s, cf) for s, cf, _ in sub], dtype=float)))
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


def _pool_arrays(pool):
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
    return m, lens, sks, skc, cs, cc, cv


def nz_shares(pool):
    """Доли разностей ≠ 0 в совокупности пилота (задача пилота и сочетание проходов SK равновероятны): у П2 и у П3."""
    m, lens, sks, skc, cs, cc, cv = _pool_arrays(pool)
    nz2 = []
    for k in range(m):
        d2 = max(0.0, cc[k] - cs[k]) - np.maximum(0.0, skc[k, :lens[k]] - sks[k, :lens[k]])
        nz2.append(float(np.mean(d2 != 0)))
    d3 = (cv - cs) ** 2 - (cc - cs) ** 2
    return float(np.mean(nz2)), float(np.mean(d3 != 0))


def power_pool(pool, n, sims=20_000, seed=SEED, shift2=0.0, chunk=2000, shift3=0.0, mode='shift', lock=False):
    """P(вердиктов П1, П2 и П3) при выборке из совокупности пилота: задача — случайная задача пилота и случайное сочетание K её
    проходов. Модели (mode): 'shift' — shift2 и shift3 прибавляются к каждой разности П2 и П3 (модель сдвига среднего);
    'nz' — сдвиг только у разностей ≠ 0 (задачи, где обе ветви решили, остаются с нулём); 'swap' — знак каждой разности П2 и П3
    меняется с вероятностью ½ (ветви взаимозаменяемы; сдвиги не используются). lock=True — ещё вердикты П2 и П3 с замком знаком
    (ключи 'P2L', 'P3L'). Возвращает словарь P1, P2, P3[, P2L, P3L]."""
    rng = np.random.default_rng(seed)
    m, lens, sks, skc, cs, cc, cv = _pool_arrays(pool)
    dd3 = (cv - cs) ** 2 - (cc - cs) ** 2
    t = {k: Counter() for k in ('P1', 'P2', 'P3', 'P2L', 'P3L')}
    for s0 in range(0, sims, chunk):
        c = min(chunk, sims - s0)
        i = rng.integers(0, m, size=(c, n))
        j = (rng.random((c, n)) * lens[i]).astype(int)
        d1 = cs[i] - sks[i, j]
        d2 = np.maximum(0.0, cc[i] - cs[i]) - np.maximum(0.0, skc[i, j] - sks[i, j])
        d3 = dd3[i].copy()
        if mode == 'shift':
            d2 = d2 + shift2
            d3 = d3 + shift3
        elif mode == 'nz':
            d2 = d2 + shift2 * (d2 != 0)
            d3 = d3 + shift3 * (d3 != 0)
        elif mode == 'swap':
            d2 = d2 * np.where(rng.random((c, n)) < 0.5, -1.0, 1.0)
            d3 = d3 * np.where(rng.random((c, n)) < 0.5, -1.0, 1.0)
        else:
            raise ValueError(mode)
        for s in range(c):
            t['P1'][rule_p1(float(d1[s].mean()), sd_limit(d1[s]), int((d1[s] > 0).sum()), int((d1[s] < 0).sum()))['verdict']] += 1
            m2, sd2, m3, sd3 = float(d2[s].mean()), sd_limit(d2[s]), float(d3[s].mean()), sd_limit(d3[s])
            t['P2'][rule_p2(m2, sd2)['verdict']] += 1
            t['P3'][rule_p3(m3, sd3)['verdict']] += 1
            if lock:
                t['P2L'][rule_p2(m2, sd2, int((d2[s] > 0).sum()), int((d2[s] < 0).sum()), lock=True)['verdict']] += 1
                t['P3L'][rule_p3(m3, sd3, int((d3[s] > 0).sum()), int((d3[s] < 0).sum()), lock=True)['verdict']] += 1
    names = dict(P1=P1_VERDICTS, P2=P2_VERDICTS, P3=P3_VERDICTS, P2L=P2_VERDICTS, P3L=P3_VERDICTS)
    keys = ('P1', 'P2', 'P3', 'P2L', 'P3L') if lock else ('P1', 'P2', 'P3')
    return {k: {v: t[k][v] / sims for v in names[k]} for k in keys}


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
            r = power_pool(pool, n, sims, seed, shift2=sh, shift3=sh3)
            pp[sc]['by_n'][str(n)] = dict(P1=r['P1'], P2=r['P2'], P3=r['P3'])
    out['pool_model'] = pp
    if n_use:
        e = pp['pilot']['by_n'][str(n_use)]
        floor = 1 / (sims + 1)
        out['expect'] = dict(n=n_use, rule='0,95 · max(P, 1/(sims + 1)) при совокупности пилота (не как ocfeat.expect_value: там max(round(0,95·P, 4), порог))',
                             P1={v: 0.95 * max(e['P1'][v], floor) for v in P1_VERDICTS},
                             P2={v: 0.95 * max(e['P2'][v], floor) for v in P2_VERDICTS},
                             P3={v: 0.95 * max(e['P3'][v], floor) for v in P3_VERDICTS}, P=e)
    out['items'] = sorted(items_by)
    out['pool_items'] = [dict(id=p['id'], C_solved=p['C_solved'], C_conf=p['C_conf'], C_vote=p['C_vote'],
                              d3=d3_of(p['C_vote'], p['C_conf'], p['C_solved']), SK_solved_mean=float(np.mean(p['sk'][:, 0])))
                         for p in pool]
    return out


LOCK_DIRS = dict(P2=(('у C меньше', '-SESOI'), ('у C больше', '+SESOI')), P3=(('голосование лучше', '-SESOI'), ('голосование хуже', '+SESOI')))


def lock_decision(sc, sims):
    """Правило PREREG §6 (записано до прогона cvo01_power4): для П2 и П3 вес направления = log₂(мощность при SESOI в эту сторону
    (модель сдвига) / max(0,0025; наибольшая доля этого вердикта при нулевом эффекте по трём моделям нуля)); мощность не меньше
    1/(sims + 1). Замок знаком берётся для правила, если сумма весов двух направлений с замком не меньше, чем без него."""
    floor = 1 / (sims + 1)
    out = {}
    for rule, dirs in LOCK_DIRS.items():
        w = {}
        for var, key in (('M4', rule), ('lock', rule + 'L')):
            parts = {}
            for verdict, alt in dirs:
                level = max(sc[nl][key][verdict] for nl in NULLS)
                power = sc[alt][key][verdict]
                parts[verdict] = dict(power=power, level=level, level_used=max(LEVEL, level),
                                      bits=float(np.log2(max(power, floor) / max(LEVEL, level))))
            w[var] = dict(parts=parts, bits=sum(p['bits'] for p in parts.values()))
        out[rule] = dict(M4=w['M4'], lock=w['lock'], adopt=bool(w['lock']['bits'] >= w['M4']['bits']))
    return out


def power_lock_report(items, ans, K, n_test, sims=20_000, seed=SEED):
    """cvo01_power4 (совет 90): при N теста — вердикты П2 и П3 без замка и с замком знаком; альтернативы — модель сдвига
    (пилот, половина, ±SESOI), нули — три модели (сдвиг всех d, сдвиг d ≠ 0, смена знака); решение lock_decision; ожидания по
    принятому варианту; ворота названия П3 (g2) по совокупности пилота."""
    pool = pilot_pool(items, ans['answers'], K)
    ps = pool_stats(pool)
    nz2, nz3 = nz_shares(pool)
    scen = {'pilot': ('shift', 0.0, 0.0), 'half': ('shift', -ps['d2'] / 2, -ps['d3'] / 2),
            '+SESOI': ('shift', SESOI_SD - ps['d2'], SESOI_BRIER - ps['d3']), '-SESOI': ('shift', -SESOI_SD - ps['d2'], -SESOI_BRIER - ps['d3']),
            '0': ('shift', -ps['d2'], -ps['d3']), '0nz': ('nz', -ps['d2'] / nz2 if nz2 else 0.0, -ps['d3'] / nz3 if nz3 else 0.0),
            'swap': ('swap', 0.0, 0.0)}
    sc = {}
    for k, (mode, s2, s3) in scen.items():
        sc[k] = power_pool(pool, n_test, sims, seed, shift2=s2, shift3=s3, mode=mode, lock=True)
        sc[k]['model'] = dict(mode=mode, shift2=s2, shift3=s3)
    dec = lock_decision(sc, sims)
    floor = 1 / (sims + 1)
    e = sc['pilot']
    use = {'P2': 'P2L' if dec['P2']['adopt'] else 'P2', 'P3': 'P3L' if dec['P3']['adopt'] else 'P3'}
    expect = dict(n=n_test, rule='0,95 · max(P, 1/(sims + 1)) при совокупности пилота; П2 и П3 — по принятому варианту',
                  P1={v: 0.95 * max(e['P1'][v], floor) for v in P1_VERDICTS},
                  P2={v: 0.95 * max(e[use['P2']][v], floor) for v in P2_VERDICTS},
                  P3={v: 0.95 * max(e[use['P3']][v], floor) for v in P3_VERDICTS})
    # ворота названия П3 при совокупности пилота: доля наборов с «голосование лучше» и верхом M4 g2 < 0 (sd_limit)
    rng = np.random.default_rng(seed + 9)
    cs = np.array([p['C_solved'] for p in pool], float)
    cv = np.array([p['C_vote'] for p in pool], float)
    cc = np.array([p['C_conf'] for p in pool], float)
    kv = np.array([p.get('C_valid', 1) for p in pool], float)      # константа: 1 при решении совета, 0 без решения (g2_of)
    g2 = (cv - cs) ** 2 - (kv - cs) ** 2
    d3 = (cv - cs) ** 2 - (cc - cs) ** 2
    both = gate_only = 0
    for _ in range(sims):
        i = rng.integers(0, len(pool), n_test)
        r3 = rule_p3(float(d3[i].mean()), sd_limit(d3[i]), int((d3[i] > 0).sum()), int((d3[i] < 0).sum()), lock=dec['P3']['adopt'])
        gate = float(g2[i].mean()) + Z * sd_limit(g2[i]) < 0
        if r3['verdict'] == 'голосование лучше':
            both += int(gate)
            gate_only += int(not gate)
    gate_p = dict(better_and_gate=both / sims, better_no_gate=gate_only / sims,
                  expect_better_and_gate=0.95 * max(both / sims, floor), expect_better_no_gate=0.95 * max(gate_only / sims, floor))
    return dict(K=K, n_test=n_test, sims=sims, seed=seed, pool=ps, nz_share=dict(P2=nz2, P3=nz3), scenarios=sc, decision=dec,
                use=use, expect=expect, p3_gate=gate_p, items=sorted(it['id'] for it in items))


def task_costs(answers, K):
    """Цена задачи теста по ответам пилота: S1 + A + C + K × средняя цена прохода SK (как цена задачи в power_report)."""
    out = []
    for r in answers:
        sk = r.get('SK') or []
        per = cvo.arm_cost(r, 'SK') / len(sk) if sk else 0.0
        out.append(cvo.arm_cost(r, 'S1') + cvo.arm_cost(r, 'A') + cvo.arm_cost(r, 'C') + K * per)
    return np.array(out, float)


def cap_part(costs, cap, est0, r_call, workers):
    """Одна часть теста под правилом старта cvo.start_need (событийная модель; рецензия, п. 1): задача тратит равномерно, время
    пропорционально цене; старт — если правило проходит, иначе все оставшиеся задачи не начаты (cut); если потраченное доходит до
    cap − r_call, следующий вызов не помещается даже один — все задачи в полёте отброшены (discarded)."""
    n, t, nxt = len(costs), 0.0, 0
    done, inflight, spent_done = [], [], 0.0

    def spent_of(x):
        return min(x[1], t - x[0])
    while True:
        while len(inflight) < workers and nxt < n:
            est = float(np.mean(done)) if done else est0
            run_sp = [spent_of(x) for x in inflight]
            need, _, _ = cvo.start_need(spent_done + sum(run_sp), run_sp, est, est0, r_call)
            if need > cap:
                return _cap_rest(costs, cap, r_call, t, inflight, done, spent_done, n - nxt)
            inflight.append((t, float(costs[nxt]), nxt))
            nxt += 1
        if not inflight:
            return dict(done=len(done), cut=0, lost=0, lost_costs=[])
        t, inflight, done, spent_done, lost = _cap_step(cap, r_call, t, inflight, done, spent_done)
        if lost is not None:
            return dict(done=len(done), cut=n - nxt, lost=len(lost), lost_costs=lost)


def _cap_step(cap, r_call, t, inflight, done, spent_done):
    """Шаг до ближайшего события: конец задачи или потраченное = cap − r_call (тогда все в полёте отброшены)."""
    spent_now = spent_done + sum(min(x[1], t - x[0]) for x in inflight)
    t_end = min(x[0] + x[1] for x in inflight)
    t_cap = t + (cap - r_call - spent_now) / len(inflight)
    if t_cap < t_end:
        return t, inflight, done, spent_done, [x[1] for x in inflight]
    t = t_end
    keep = []
    for x in inflight:
        if x[0] + x[1] <= t + 1e-15:
            spent_done += x[1]
            done.append(x[1])
        else:
            keep.append(x)
    return t, keep, done, spent_done, None


def _cap_rest(costs, cap, r_call, t, inflight, done, spent_done, n_cut):
    """Старт остановлен: доработать задачи в полёте (или отбросить их, если потраченное дойдёт до cap − r_call)."""
    while inflight:
        t, inflight, done, spent_done, lost = _cap_step(cap, r_call, t, inflight, done, spent_done)
        if lost is not None:
            return dict(done=len(done), cut=n_cut, lost=len(lost), lost_costs=lost)
    return dict(done=len(done), cut=n_cut, lost=0, lost_costs=[])


def cap_sim(costs, part_sizes, caps, est0, r_call, workers, sims=20_000, seed=SEED, model='boot'):
    """Предел трат частей теста под правилом старта (рецензия ae1c97020ef4884ed, п. 1). model 'boot' — бутстреп 12 задач пилота
    на каждый повтор (неопределённость совокупности), задачи частей — из него; 'fixed' — совокупность = задачи пилота; 'lognorm' —
    логнормальная цена со средним и CV пилота (хвост дороже наибольшей задачи пилота). Доли: часть останавливает старт; есть
    отброшенные посреди задачи; пропусков больше 10 (СТОП по доле 0,9 при N 101)."""
    rng = np.random.default_rng(seed)
    costs = np.asarray(costs, float)
    m, cv = float(costs.mean()), float(costs.std(ddof=1) / costs.mean())
    s2 = float(np.log(1 + cv ** 2))
    any_cut = any_lost = over10 = 0
    n_cut, n_lost, lost_c, all_c = [], [], [], []
    for _ in range(sims):
        pop = costs[rng.integers(0, len(costs), len(costs))] if model == 'boot' else costs
        cut = lost = 0
        for n, cap in zip(part_sizes, caps):
            c = (rng.lognormal(np.log(m) - s2 / 2, np.sqrt(s2), n) if model == 'lognorm' else pop[rng.integers(0, len(pop), n)])
            r = cap_part(c, cap, est0, r_call, workers)
            cut += r['cut']
            lost += r['lost']
            lost_c += r['lost_costs']
            all_c += list(c)
        any_cut += cut > 0
        any_lost += lost > 0
        over10 += cut + lost > 10
        n_cut.append(cut)
        n_lost.append(lost)
    return dict(model=model, sims=sims, p_any_cut=any_cut / sims, p_any_lost=any_lost / sims, p_missing_over_10=over10 / sims,
                mean_cut=float(np.mean(n_cut)), mean_lost=float(np.mean(n_lost)),
                lost_cost_mean=float(np.mean(lost_c)) if lost_c else None, cost_mean=float(np.mean(all_c)))


def cap_report(items, ans, K, sims=20_000, seed=SEED):
    """Модель предела трат для PREREG §12 по константам регистрации (части и пределы — make_jobs_cvo; цена задачи — пилот)."""
    import make_jobs_cvo as mj          # здесь, а не наверху: make_jobs_cvo сам загружает analyze_cvo
    costs = task_costs(ans['answers'], K)
    ps = mj.parts(REG)
    sizes = [b - a + 1 for a, b in ps]
    caps = mj.part_caps(REG)
    r_call = cvo.Budget(1.0, REG['model']).bound(cvo.START_IN_BYTES, REG['max_tokens'])
    out = dict(costs=costs.tolist(), cost_mean=float(costs.mean()), cost_cv=float(costs.std(ddof=1) / costs.mean()),
               part_sizes=sizes, caps=caps, est0=REG['est_item_usd'], r_call=r_call, task_hi=cvo.TASK_HI, workers=REG['workers'])
    for j, mdl in enumerate(('boot', 'fixed', 'lognorm')):
        out[mdl] = cap_sim(costs, sizes, caps, REG['est_item_usd'], r_call, REG['workers'], sims, seed + 70 + j, mdl)
    return out


def render_power_lock(rep):
    L = [f"cvo01_power4: N {rep['n_test']}, K {rep['K']}, повторов {rep['sims']}; доля d ≠ 0 в совокупности пилота: П2 "
         f"{rep['nz_share']['P2']:.4f}, П3 {rep['nz_share']['P3']:.4f}"]
    for k, v in rep['scenarios'].items():
        md = v['model']
        L.append(f"сценарий {k} ({md['mode']}, сдвиг П2 {md['shift2']:+.4f}, П3 {md['shift3']:+.4f}):")
        for key in ('P1', 'P2', 'P2L', 'P3', 'P3L'):
            L.append(f"  {key}: " + ', '.join(f'{a} {b:.4f}' for a, b in v[key].items()))
    for rule, d in rep['decision'].items():
        for var in ('M4', 'lock'):
            L.append(f"{rule} {var}: сумма весов {d[var]['bits']:.3f} бит — " + '; '.join(
                f"{vv}: мощность {p['power']:.4f}, уровень {p['level']:.4f} (берётся {p['level_used']:.4f}), {p['bits']:.3f} бит"
                for vv, p in d[var]['parts'].items()))
        L.append(f"{rule}: замок знаком {'берётся' if d['adopt'] else 'не берётся'}")
    e = rep['expect']
    L.append(f"ожидания при N {e['n']} ({e['rule']}): П1 " + ', '.join(f'{a} {b:.4f}' for a, b in e['P1'].items())
             + '; П2 ' + ', '.join(f'{a} {b:.4f}' for a, b in e['P2'].items())
             + '; П3 ' + ', '.join(f'{a} {b:.4f}' for a, b in e['P3'].items()))
    g = rep['p3_gate']
    L.append(f"ворота названия П3 при совокупности пилота: «голосование лучше» и ворота пройдены {g['better_and_gate']:.4f}, "
             f"«голосование лучше» без ворот {g['better_no_gate']:.4f}; ожидания {g['expect_better_and_gate']:.4f} и "
             f"{g['expect_better_no_gate']:.4f}")
    if rep.get('cap'):
        c = rep['cap']
        L.append(f"предел трат: цены задач пилота (K {rep['K']}) — средняя {c['cost_mean']:.5f} $, CV {c['cost_cv']:.3f}; части "
                 f"{c['part_sizes']}, пределы {c['caps']}; цена задачи из регистрации {c['est0']}, запас начатой задаче "
                 f"{c['task_hi']} × цены, граница вызова {c['r_call']:.5f} $, потоков {c['workers']}")
        for mdl in ('boot', 'fixed', 'lognorm'):
            m = c[mdl]
            L.append(f"  модель {mdl}: старт остановлен хотя бы в одной части {m['p_any_cut']:.4f}, отброшены задачи посреди работы "
                     f"{m['p_any_lost']:.4f}, пропусков больше 10 {m['p_missing_over_10']:.4f}; в среднем не начато {m['mean_cut']:.3f}, "
                     f"отброшено {m['mean_lost']:.4f}; цена отброшенных {m['lost_cost_mean']}, средняя цена задачи {m['cost_mean']:.5f}")
    return '\n'.join(L)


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
    if out.get('descr'):
        L += render_descr(out['descr'])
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
    g = sub.add_parser('power4', help='замок знаком для П2 и П3: мощность, три модели нуля, решение (совет 90)')
    g.add_argument('--items', nargs='+', required=True)
    g.add_argument('--answers', nargs='+', required=True)
    g.add_argument('--templates', default='T5')
    g.add_argument('--k', type=int, required=True)
    g.add_argument('--n-test', type=int, required=True)
    g.add_argument('--sims', type=int, default=20_000)
    g.add_argument('--out', required=True)
    a = ap.parse_args(argv)
    if a.cmd == 'power4':
        items, ans, n0 = load(a.items, a.answers, a.templates.split(','))
        rep = power_lock_report(items, ans, a.k, a.n_test, sims=a.sims)
        rep['n0'] = n0
        rep['cap'] = cap_report(items, ans, a.k, sims=a.sims)
        json.dump(rep, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(render_power_lock(rep))
        return 0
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
