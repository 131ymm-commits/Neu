#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STREAMS-01: проверка закономерностей разведки на свежем окне 03.12–09.12.2026 (вес 0; PREDICT-STREAMS-01.md).
Правда — от мира: счёта потоков за окно, которого при регистрации ещё не было. Ряды, подгонки и запросы — тем же кодом explore.py
(импорт, а не копия). Только стандартная библиотека и numpy.
Режимы:
  register FROZEN PROBE2 OUT_JSON  — по замороженным файлам разведки (коммит 07923673): сверка модели с predictions.json, базовые
                                      линии, заявленные закономерности, их проверяемость и мощность. Сеть не трогает.
  collect TODAY OUT_DIR            — счёта окна [TODAY − 7, TODAY) теми же функциями explore.py и повтор окна подгонки поиска GitHub
                                      (дрейф). Не раньше TODAY + 48 ч (каталогу USGS — как у U; независимая проверка, п. 9).
  score REG_JSON ACT_DIR FROZEN PROBE2 OUT_JSON — оценка: покрытие интервалов, закономерности, базовые линии, дрейф.
  usgs30 TODAY OUT_JSON            — b-значение M ≥ 4,5 за 30 суток до TODAY (закономерность U). Не раньше TODAY + 48 ч.
  score_u REG_JSON USGS30_JSON OUT_JSON — оценка закономерности U.
  hashes OUT_JSON FILE…  /  check HASH_JSON — хеши регистрации и их сверка."""
import collections
import datetime as dt
import hashlib
import json
import math
import os
import statistics
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explore as EX  # noqa: E402

WINDOW = tuple(dt.date(2026, 12, 3) + dt.timedelta(days=k) for k in range(7))   # чт 03.12 … ср 09.12: каждый день недели по разу
LAST_FIT = dt.date(2026, 12, 1)       # последние полные сутки подгонки разведки
Z_T = 1.6448536269514722              # тренд: сдвиг от уровня 01.12 в заявленную сторону больше 1,645 ст. ош. (одна сторона, 0,05)
RHO_MAX = 0.95                        # автокорреляция остатков подгонки (шаг 1 сутки) — в [0; 0,95]
COLLECT_AFTER_H = 48                  # сбор окна — не раньше TODAY + 48 ч
HOLIDAY = (dt.date(2026, 11, 26), dt.date(2026, 11, 27))   # четвёртый четверг ноября 2026 и пятница после него (вычислено)
SEED_REF = 20261203                   # зерно миров опоры главной меры (refsim)
REF_Q = 0.95                          # правило главной меры: доля провалов выше 95-го процентиля миров «все верны» — поиск обманулся
Z95 = 1.959963984540054
T_CLAIM = 2.0                         # тренд заявлен, если |b| / ст. ош. МНК ≥ 2 на подгонке
P_PERM_MAX = 0.01                     # недельный цикл заявлен, если p перестановок разведки ≤ 0,01
POWER_MIN = 0.8                       # закономерность проверяема в окне, если её мощность ≥ 0,8
OSM_URL = 'https://planet.openstreetmap.org/replication/minute/'
U_DAYS = 30
U_END = dt.date(2027, 1, 2)           # окно b-значения: [03.12.2026, 02.01.2027)


def phi(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def l1p(v):
    return math.log(float(v) + 1.0)


def mean(v):
    return sum(v) / len(v)


def load(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


# ───────────── замороженные ряды разведки и подгонка
def frozen_series(frozen, probe2):
    """Ряды ровно так, как их получила подгонка в explore.main: те же источники, отборы и порядок."""
    out = {}
    for name, rows in load(os.path.join(frozen, 'part_search.json')).items():
        out[f'github:{name}'] = [(r['date'], r['count']) for r in rows]
    v = load(probe2)['search_daily']
    out['github:pr_total'] = [(r['date'], r['prs']) for r in v]
    out['github:issues_total'] = [(r['date'], r['issues']) for r in v]
    g = load(os.path.join(frozen, 'part_go.json'))
    gd = collections.Counter()
    for k, c in g['hourly'].items():
        gd[k[:10]] += c
    days_full = sorted(gd)[1:]                                   # как в explore.main: первые сутки окна отброшены
    out['go:versions_per_day'] = [(d, gd[d]) for d in days_full]
    out['gharchive:bytes_per_day'] = [(r['date'], r['bytes_day']) for r in load(os.path.join(frozen, 'part_gharchive.json'))]
    return {k: [(d, y) for d, y in rows if y is not None] for k, rows in out.items()}


def fit_info(rows):
    """Подгонка explore.fit на последних FIT_DAYS сутках. Сверх explore: ст. ош. МНК наклона; автокорреляция остатков ρ (шаг 1 сутки) и
    множитель κ = √((1 + ρ)/(1 − ρ)), ρ в [0; RHO_MAX]; уровень последних суток L (среднее по дням недели) и его доля дисперсии v_last."""
    rows = rows[-EX.FIT_DAYS:]
    dates = [dt.date.fromisoformat(d) for d, _ in rows]
    if any((b - a).days != 1 for a, b in zip(dates, dates[1:])):
        raise ValueError('даты подгонки идут не подряд: индекс времени explore.daily_model — номер строки')
    y = [c for _, c in rows]
    dows = [d.weekday() for d in dates]
    beta, res, _ = EX.fit(y, dows)
    n = len(y)
    X = EX.design(n, dows)
    rss = float(np.sum(res ** 2))
    s2 = rss / (n - 8)
    xtxi = np.linalg.inv(X.T @ X)
    rho = float(np.sum(res[1:] * res[:-1]) / rss) if rss > 0 else 0.0
    rc = min(max(rho, 0.0), RHO_MAX)
    xl = np.array([1.0, (n - 1) / 7.0] + [1.0 / 7.0] * 6)          # последние сутки подгонки; дни недели — поровну, как в окне
    return dict(dates=dates, y=y, dows=dows, beta=[float(b) for b in beta], res=[float(r) for r in res], n=n, sigma=math.sqrt(s2),
                se_b=math.sqrt(s2 * float(xtxi[1, 1])), rho=rho, rho_used=rc, kappa=math.sqrt((1.0 + rc) / (1.0 - rc)),
                L_last=float(xl @ beta), v_last=float(xl @ xtxi @ xl))


def weekday_profile(beta, days):
    """Сдвиги дней недели из подгонки (понедельник — 0), центрированные по дням окна."""
    eff = [0.0] + [float(beta[1 + w]) for w in range(1, 7)]
    w = [eff[d.weekday()] for d in days]
    m = mean(w)
    return [x - m for x in w]


def baselines(fi, days):
    """B1 — медиана четырёх последних тех же дней недели; B2 — тренд без дней недели (МНК по log(y + 1)); B3 — последнее значение."""
    y, dates, n = fi['y'], fi['dates'], fi['n']
    ly = np.log(np.asarray(y, float) + 1.0)
    X0 = np.column_stack([np.ones(n), np.arange(n) / 7.0])
    b0, *_ = np.linalg.lstsq(X0, ly, rcond=None)
    out = {}
    for d in days:
        same = [yy for dd, yy in zip(dates, y) if dd.weekday() == d.weekday()][-4:]
        k = (d - dates[-1]).days
        out[d.isoformat()] = dict(B1=float(statistics.median(same)), B2=math.exp(float(b0[0]) + float(b0[1]) * (n - 1 + k) / 7.0) - 1.0,
                                  B3=float(y[-1]))
    return out


def trend_pattern(fi, days):
    """Закономерность T: рост (спад) продолжается после последних суток подгонки. Ноль — «рост встал 01.12»: уровень окна равен
    подогнанному уровню 01.12 (L_last). Статистика — средний log(y + 1) окна минус L_last; при продолжении ожидается b·Δ, Δ — недели от
    01.12 до середины окна. Ст. ош. — σ·√(1/7 + v_last), умноженная на κ (автокорреляция остатков; κ — предел больших выборок, для 7 суток
    он больше точного — мощность занижена, вывод по формуле). Заявка — как у разведки: |b| / ст. ош. МНК ≥ 2 (без κ: это правило поиска)."""
    b, se_b, sig, kap = fi['beta'][1], fi['se_b'], fi['sigma'], fi['kappa']
    t_last = (fi['dates'][-1] - fi['dates'][0]).days
    t_win = [(d - fi['dates'][0]).days for d in days]
    delta_w = (mean(t_win) - t_last) / 7.0
    se_iid = sig * math.sqrt(1.0 / len(days) + fi['v_last'])
    se_diff = kap * se_iid
    shift = b * delta_w
    claimed = abs(b) / se_b >= T_CLAIM if se_b > 0 else False
    power = phi(abs(shift) / se_diff - Z_T) if se_diff > 0 else 1.0
    return dict(b_week=b, se_b=se_b, t_b=(b / se_b if se_b > 0 else None), t_b_kappa=(b / (kap * se_b) if se_b > 0 else None), rho=fi['rho'],
                kappa=kap, L_last=fi['L_last'], v_last=fi['v_last'], delta_weeks=delta_w, expected_shift=shift, se_diff_iid=se_iid,
                se_diff=se_diff, direction=(1 if b > 0 else -1), claimed=claimed, power=power,
                power_iid=(phi(abs(shift) / se_iid - Z_T) if se_iid > 0 else 1.0), false_pass_if_null=1.0 - phi(Z_T),
                testable=bool(claimed and power >= POWER_MIN), null=f'рост встал {fi["dates"][-1].isoformat()}')


def weekly_pattern(fi, p_perm, days):
    """Закономерность W: профиль дней недели. Проверка в окне — вычитание профиля уменьшает разброс окна вокруг его среднего и тренда.
    Мощность при шуме AR(1) с ρ остатков подгонки: w·e ~ N(0, σ²·wᵀRw), R_ij = ρ^|i − j| → k = SS(w) / (2σ·√(wᵀRw)); при ρ = 0
    k = √SS(w) / (2σ). Ложный проход при нуле (профиля нет) — 1 − Φ(k)."""
    w = weekday_profile(fi['beta'], days)
    ss = sum(x * x for x in w)
    rc = fi['rho_used']
    t = [(d - days[0]).days for d in days]
    wrw = sum(w[i] * w[j] * rc ** abs(t[i] - t[j]) for i in range(len(w)) for j in range(len(w)))
    k_iid = math.sqrt(ss) / (2.0 * fi['sigma']) if fi['sigma'] > 0 else float('inf')
    k = ss / (2.0 * fi['sigma'] * math.sqrt(wrw)) if fi['sigma'] > 0 and wrw > 0 else float('inf')
    claimed = p_perm <= P_PERM_MAX and fi['sigma'] > 0             # ряд без разброса (одни нули) — вырожден, закономерности нет
    return dict(profile={d.isoformat(): x for d, x in zip(days, w)}, ss_profile=ss, wRw=wrw, rho=fi['rho'], k=k, k_iid=k_iid, power=phi(k),
                power_iid=phi(k_iid), false_pass_if_null=1.0 - phi(k), p_perm=p_perm, claimed=claimed, testable=bool(claimed and phi(k) >= POWER_MIN))


def holiday_diag(fi, days):
    """Праздник в подгонке (описательно): остатки 26.11 и 27.11 и сдвиг среднего прогноза log по окну, если эти сутки исключить."""
    resid = dict(zip([d.isoformat() for d in fi['dates']], fi['res']))
    keep = [i for i, d in enumerate(fi['dates']) if d not in HOLIDAY]
    X = EX.design(fi['n'], fi['dows'])
    ly = np.log(np.asarray(fi['y'], float) + 1.0)
    b2, *_ = np.linalg.lstsq(X[keep], ly[keep], rcond=None)

    def win_mean(beta):
        v = []
        for d in days:
            x = np.zeros(8)
            x[0], x[1] = 1.0, (d - fi['dates'][0]).days / 7.0
            if d.weekday() > 0:
                x[1 + d.weekday()] = 1.0
            v.append(float(x @ np.asarray(beta)))
        return mean(v)
    sh = win_mean(b2) - win_mean(fi['beta'])
    return dict(resid={h.isoformat(): resid.get(h.isoformat()) for h in HOLIDAY}, window_log_shift_without_holiday=sh,
                shift_over_sigma=(sh / fi['sigma'] if fi['sigma'] > 0 else None))


def osm_fit(bands):
    """Наклон «час пика ~ долгота» (ч на 15°) тем же путём, что explore.series_osm, и его ст. ош. МНК по полосам."""
    bb = {int(k): v for k, v in bands.items()}
    keys = sorted(bb)
    lon = np.array([-180 + 15 * b + 7.5 for b in keys])
    ph = np.unwrap(np.array([bb[b]['peak_hour_utc'] for b in keys]) * 2 * np.pi / 24) * 24 / (2 * np.pi)
    coef = np.polyfit(lon, ph, 1)
    resid = ph - np.polyval(coef, lon)
    m = len(keys)
    se = math.sqrt(float(np.sum(resid ** 2)) / (m - 2) / float(np.sum((lon - lon.mean()) ** 2))) * 15 if m > 2 else float('nan')
    return float(coef[0] * 15), se, m


def osm_pattern(osm):
    s0, se0, m = osm_fit(osm['bands'])
    gap = s0 + 1.0                                               # отклонение от −1 ч на 15° (местное солнечное время)
    claimed = abs(gap) > Z95 * se0
    power = phi((abs(gap) - Z95 * se0) / se0) if se0 > 0 else 1.0
    return dict(slope0=s0, se0=se0, bands=m, slope0_explore=osm['slope_hours_per_15deg'], direction=(1 if gap > 0 else -1),
                claimed=bool(claimed), power=power, false_pass_if_null=1.0 - phi(Z95), testable=bool(claimed and power >= POWER_MIN))


def usgs_patterns(u):
    b0, n0 = u['b_value'], u['m45']
    n30 = U_DAYS * n0 / 365.0
    thr = 1.0 / (1.0 - Z95 / math.sqrt(n30))                    # b̂ − Z·b̂/√n > 1  ⇔  b̂ > 1 / (1 − Z/√n)
    power = 1.0 - phi((thr - b0) / (b0 / math.sqrt(n30)))
    false_pass = 1.0 - phi((thr - 1.0) / (1.0 / math.sqrt(n30)))
    claimed = b0 - Z95 * u['b_se'] > 1.0
    f = u['forecast_next_week_m45']
    return dict(week=dict(window=[WINDOW[0].isoformat(), WINDOW[-1].isoformat()], point=f['point'], pi80=f['pi80'], pi95=f['pi95']),
                b=dict(b0=b0, se0=u['b_se'], n0=n0, window=[(U_END - dt.timedelta(days=U_DAYS)).isoformat(), (U_END - dt.timedelta(days=1)).isoformat()],
                       n_expected=n30, threshold_at_n_expected=thr, power=power, false_pass_if_null=false_pass, claimed=bool(claimed),
                       testable=bool(claimed and power >= POWER_MIN)))


def wilson(k, n, z=Z95):
    """Интервал Уилсона для доли k/n (95 %). Закономерности зависимы (общий источник и снимок): при положительной зависимости
    дисперсия доли больше биномиальной, и интервал узок (вывод по формуле дисперсии суммы)."""
    if not n:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [c - h, c + h]


def kind_summary(patterns, scored=False):
    """Сводка по видам закономерностей окна (T и W — раздельно, CLAUDE.md «разные задачи в один тест не сливать») и по окну в целом.
    U (окно 30 суток) и O — отдельно, в долю окна не входят."""
    out = {}
    for kind in ('T', 'W', 'окно (T + W)'):
        ps = [p for p in patterns if (p['kind'] in ('T', 'W') if kind.startswith('окно') else p['kind'] == kind)]
        tst = [p for p in ps if p['testable']]
        e = dict(claimed=sum(p['claimed'] for p in ps), testable=len(tst),
                 expected_fail_share_if_all_true=(mean([1 - p['power'] for p in tst]) if tst else None),
                 expected_pass_share_if_all_null=(mean([p['false_pass_if_null'] for p in tst]) if tst else None))
        if scored:
            sc = [p for p in tst if p.get('holds') is not None]
            fl = [p['id'] for p in sc if not p['holds']]
            e.update(scored=len(sc), failed=len(fl), failed_ids=fl, fail_share=(len(fl) / len(sc) if sc else None), wilson95=wilson(len(fl), len(sc)),
                     not_scored=[p['id'] for p in tst if p.get('holds') is None],
                     expected_fail_share_if_all_true_scored=(mean([1 - p['power'] for p in sc]) if sc else None))
        out[kind] = e
    return out


def sim_series(fi, beta, rng, extra=8):
    """Выдуманный ряд по подгонке разведки: log(y + 1) = Xβ + e, e — AR(1) с ρ остатков (в [0; RHO_MAX]) и предельной ст. откл. σ;
    счёт — целое ≥ 0. Даты — подгонка и ещё extra суток (окно — индексы n + 1 … n + 7)."""
    n = fi['n']
    d0 = fi['dates'][0]
    dates = [d0 + dt.timedelta(days=k) for k in range(n + extra)]
    X = EX.design(len(dates), [d.weekday() for d in dates])
    rho, sig = fi['rho_used'], fi['sigma']
    e = np.empty(len(dates))
    e[0] = rng.normal(0, sig)
    for k in range(1, len(dates)):
        e[k] = rho * e[k - 1] + math.sqrt(1 - rho * rho) * rng.normal(0, sig)
    y = np.maximum(0, np.round(np.exp(X @ np.asarray(beta) + e) - 1))
    return dates, y


def run_pipeline(dates, y, n):
    """Тот же конвейер, что у разведки и регистрации: подгонка и перестановки explore.daily_model, заявка и мощность T и W, проверка в окне."""
    rows = [(d.isoformat(), float(v)) for d, v in zip(dates[:n], y[:n])]
    m = EX.daily_model([d for d, _ in rows], [v for _, v in rows])
    fi = fit_info(rows)
    tp, wp = trend_pattern(fi, WINDOW), weekly_pattern(fi, m['p_perm_weekday'], WINDOW)
    act = {d.isoformat(): float(v) for d, v in zip(dates[n:], y[n:]) if d in WINDOW}
    out = {}
    for kind, pat in (('T', tp), ('W', wp)):
        h = None
        if pat['testable']:
            h = (trend_score(tp, act) if kind == 'T' else weekly_score(wp, tp['b_week'], act))['holds']
        out[kind] = dict(claimed=pat['claimed'], testable=pat['testable'], holds=h, power=pat['power'])
    return out


def refsim(fits, n_worlds=200, seed=SEED_REF):
    """Опора главной меры (независимая проверка, п. 2): миры, где все закономерности разведки верны (β — подгонка разведки, шум AR(1)
    с её σ и ρ), и нулевые миры (тренд и дни недели нулевые). В каждом мире — весь конвейер: заявка → проверяемость → проверка в окне.
    Доля проваленных среди проверяемых закономерностей окна — распределение по мирам; доля прошедших в нулевых мирах."""
    rng = np.random.default_rng(seed)
    res = dict(n_worlds=n_worlds, seed=seed, true=dict(shares=[], n_testable=[], by_series={}), null=dict(claimed=0, testable=0, passed=0, by_kind={}))
    for name in fits:
        res['true']['by_series'][name] = {k: dict(testable=0, failed=0) for k in ('T', 'W')}
    for kind in ('T', 'W'):
        res['null']['by_kind'][kind] = dict(claimed=0, testable=0, passed=0)
    for _ in range(n_worlds):
        nt = nf = 0
        for name, fi in fits.items():
            dates, y = sim_series(fi, fi['beta'], rng)
            r = run_pipeline(dates, y, fi['n'])
            for kind in ('T', 'W'):
                if r[kind]['testable']:
                    nt += 1
                    nf += not r[kind]['holds']
                    res['true']['by_series'][name][kind]['testable'] += 1
                    res['true']['by_series'][name][kind]['failed'] += not r[kind]['holds']
            b0 = [fi['beta'][0], 0.0] + [0.0] * 6
            dates, y = sim_series(fi, b0, rng)
            r = run_pipeline(dates, y, fi['n'])
            for kind in ('T', 'W'):
                z = res['null']['by_kind'][kind]
                z['claimed'] += r[kind]['claimed']
                z['testable'] += r[kind]['testable']
                z['passed'] += bool(r[kind]['testable'] and r[kind]['holds'])
        res['true']['n_testable'].append(nt)
        if nt:
            res['true']['shares'].append(nf / nt)
    sh = np.array(res['true']['shares'])
    res['true'].update(mean_fail_share=(float(sh.mean()) if len(sh) else None),
                       q50=(float(np.quantile(sh, 0.5)) if len(sh) else None), q95=(float(np.quantile(sh, 0.95)) if len(sh) else None),
                       mean_testable=float(np.mean(res['true']['n_testable'])))
    for kind in ('T', 'W'):
        z = res['null']['by_kind'][kind]
        z['pass_share_among_testable'] = (z['passed'] / z['testable'] if z['testable'] else None)
    return res


def register(frozen, probe2, out_json, n_worlds=200):
    pred = load(os.path.join(frozen, 'predictions.json'))
    series = frozen_series(frozen, probe2)
    reg = dict(window=[d.isoformat() for d in WINDOW], last_fit=LAST_FIT.isoformat(), z_trend=Z_T, t_claim=T_CLAIM, rho_max=RHO_MAX,
               p_perm_max=P_PERM_MAX, power_min=POWER_MIN, collect_after_h=COLLECT_AFTER_H, series={}, patterns=[])
    fits = {}
    for name, m in pred['series'].items():
        rows = series[name]
        same = json.loads(json.dumps(EX.daily_model([d for d, _ in rows], [y for _, y in rows]))) == m
        fi = fit_info(rows)
        fits[name] = fi
        if fi['dates'][-1] != LAST_FIT:
            raise ValueError(f'{name}: последние сутки подгонки {fi["dates"][-1]}, а не {LAST_FIT}')
        fc = {r['date']: r for r in m['forecast']}
        tp, wp = trend_pattern(fi, WINDOW), weekly_pattern(fi, m['p_perm_weekday'], WINDOW)
        reg['series'][name] = dict(model_reproduced=same, n_fit=fi['n'], sigma=fi['sigma'], rho=fi['rho'], forecast={d.isoformat(): fc[d.isoformat()] for d in WINDOW},
                                   baselines=baselines(fi, WINDOW), trend=tp, weekly=wp, holiday=holiday_diag(fi, WINDOW))
        reg['patterns'].append(dict(id=f'T:{name}', kind='T', series=name, claimed=tp['claimed'], testable=tp['testable'], power=tp['power'],
                                    false_pass_if_null=tp['false_pass_if_null'], direction=tp['direction']))
        reg['patterns'].append(dict(id=f'W:{name}', kind='W', series=name, claimed=wp['claimed'], testable=wp['testable'], power=wp['power'],
                                    false_pass_if_null=wp['false_pass_if_null']))
    op = osm_pattern(load(os.path.join(frozen, 'part_osm.json')))
    reg['osm'] = op
    reg['patterns'].append(dict(id='O:osm_slope', kind='O', series='osm', claimed=op['claimed'], testable=op['testable'], power=op['power'],
                                false_pass_if_null=op['false_pass_if_null'], direction=op['direction']))
    up = usgs_patterns(load(os.path.join(frozen, 'part_usgs.json')))
    reg['usgs'] = up
    reg['patterns'].append(dict(id='U:usgs_b_gt_1', kind='U', series='usgs', claimed=up['b']['claimed'], testable=up['b']['testable'],
                                power=up['b']['power'], false_pass_if_null=up['b']['false_pass_if_null'], direction=1))
    reg['summary'] = dict(all_models_reproduced=all(s['model_reproduced'] for s in reg['series'].values()), by_kind=kind_summary(reg['patterns']))
    t0 = time.time()
    reg['refsim'] = refsim(fits, n_worlds) if n_worlds else None
    if reg['refsim']:
        reg['refsim']['seconds'] = round(time.time() - t0, 1)
        reg['refsim']['rule'] = (f'доля проваленных проверяемых закономерностей окна выше {REF_Q:.0%}-го процентиля миров «все верны» — '
                                 '«поиск обманулся сильнее шума»; иначе — «не отличить от шума» (вес 0)')
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)
    print(f"модель воспроизведена во всех рядах: {reg['summary']['all_models_reproduced']}")
    for p in reg['patterns']:
        print(f"{p['id']}: заявлена {p['claimed']}, проверяема {p['testable']}, мощность {p['power']:.4f}, ложный проход при нуле {p['false_pass_if_null']:.4f}")
    for name, s in reg['series'].items():
        t, w, h = s['trend'], s['weekly'], s['holiday']
        print(f"{name}: ρ остатков {s['rho']:+.3f}, κ {t['kappa']:.3f}; T: сдвиг {t['expected_shift']:+.4f}, ст. ош. {t['se_diff']:.4f} (без κ {t['se_diff_iid']:.4f}), "
              f"мощность {t['power']:.4f} (без κ {t['power_iid']:.4f}); W: k {w['k']:.3f} (без ρ {w['k_iid']:.3f}); праздник: остатки "
              f"{', '.join(f'{d} {r:+.4f}' for d, r in h['resid'].items() if r is not None)}; сдвиг прогноза окна без праздника "
              f"{h['window_log_shift_without_holiday']:+.4f} ({h['shift_over_sigma']:+.3f} σ)")
    for kind, s in reg['summary']['by_kind'].items():
        print(f"{kind}: заявлено {s['claimed']}, проверяемо {s['testable']}; ожидаемая доля провалов, если все верны (формула): {s['expected_fail_share_if_all_true']}; "
              f"ожидаемая доля проходов, если все ложны (формула): {s['expected_pass_share_if_all_null']}")
    rs = reg['refsim']
    if rs:
        t = rs['true']
        print(f"миры «все верны» ({rs['n_worlds']}, {rs['seconds']} с): доля провалов среди проверяемых — среднее {t['mean_fail_share']}, медиана {t['q50']}, "
              f"95-й процентиль {t['q95']}; проверяемых в мире в среднем {t['mean_testable']}")
        for name, bs in t['by_series'].items():
            print(f"  {name}: " + '; '.join(f"{k} проверяем в {v['testable']} из {rs['n_worlds']}, провалов {v['failed']}" for k, v in bs.items()))
        for kind, z in rs['null']['by_kind'].items():
            print(f"нулевые миры, {kind}: заявлено {z['claimed']}, проверяемо {z['testable']}, прошли {z['passed']} (доля среди проверяемых {z['pass_share_among_testable']})")
        print(f"правило главной меры: {rs['rule']}")
    print(f"OSM: наклон {op['slope0']:.4f} (explore {op['slope0_explore']}), ст. ош. {op['se0']:.4f}, полос {op['bands']}")
    print(f"USGS: неделя {up['week']}; b0 {up['b']['b0']}, n за 30 сут ≈ {up['b']['n_expected']:.1f}, порог {up['b']['threshold_at_n_expected']:.4f}")
    return reg


# ───────────── сбор окна (после 10.12.2026 06:00 UTC)
def totals(days):
    """Общие счёта PR и задач — те же запросы, что probe_volume.py (строки запросов без «/», адрес совпадает)."""
    rows = []
    for d in days:
        pr, f1 = EX.search_count(f'is:pr created:{d.isoformat()}')
        time.sleep(6.5)
        iss, f2 = EX.search_count(f'is:issue created:{d.isoformat()}')
        time.sleep(6.5)
        rows.append(dict(date=d.isoformat(), prs=pr, prs_flag=f1, issues=iss, issues_flag=f2))
    return rows


def osm_state(seq=None):
    if seq is None:
        url = OSM_URL + 'state.txt'
    else:
        s = f'{seq:09d}'
        url = f'{OSM_URL}{s[:3]}/{s[3:6]}/{s[6:]}.state.txt'
    _, body, _ = EX.http(url)
    st = dict(ln.split('=', 1) for ln in body.decode().splitlines() if '=' in ln and not ln.startswith('#'))
    ts = dt.datetime.fromisoformat(st['timestamp'].replace('\\:', ':').replace('Z', '+00:00'))
    return int(st['sequenceNumber']), ts


def osm_seq_at(t_end):
    seq, ts = osm_state()
    for _ in range(6):
        dm = round((ts - t_end).total_seconds() / 60.0)
        if dm == 0:
            break
        seq, ts = osm_state(seq - dm)
    return seq, ts


def osm_window(t_end, days=7, step_min=15):
    """explore.series_osm как есть, но «текущая» правка — та, что на t_end: подменяется только ответ state.txt."""
    seq_end, ts_end = osm_seq_at(t_end)
    real = EX.http

    def fake(url, *a, **k):
        if url == OSM_URL + 'state.txt':
            return 200, f'sequenceNumber={seq_end}\n'.encode(), {}
        return real(url, *a, **k)
    EX.http = fake
    try:
        r = EX.series_osm(days=days, step_min=step_min)
    finally:
        EX.http = real
    r['seq_end'], r['seq_end_time'] = seq_end, ts_end.isoformat()
    return r


def collect(today, out_dir, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    t_end = dt.datetime.combine(today, dt.time(), dt.timezone.utc)
    if today != WINDOW[-1] + dt.timedelta(days=1):
        raise SystemExit(f'окно зарегистрировано на {WINDOW[0]} … {WINDOW[-1]}: TODAY должен быть {WINDOW[-1] + dt.timedelta(days=1)}')
    if now < t_end + dt.timedelta(hours=COLLECT_AFTER_H):
        raise SystemExit(f'рано: {now.isoformat(timespec="seconds")} < {(t_end + dt.timedelta(hours=COLLECT_AFTER_H)).isoformat()}')
    os.makedirs(out_dir, exist_ok=True)
    res = dict(started=now.isoformat(timespec='seconds'), today=today.isoformat())
    with open(os.path.join(out_dir, 'part_meta.json'), 'w', encoding='utf-8') as f:       # время начала сбора (независимая проверка, п. 5)
        json.dump(dict(started=res['started'], today=res['today'], run_id=os.environ.get('GITHUB_RUN_ID'), sha=os.environ.get('GITHUB_SHA')), f)

    def part(key, fn):
        print(f'{key}…', flush=True)
        t1 = time.time()
        try:
            res[key] = fn()
        except Exception as e:                                   # noqa: BLE001
            res[key] = dict(error=f'{type(e).__name__}: {str(e)[:300]}')
            print(f'  {key}: сбой {res[key]["error"]}', flush=True)
        with open(os.path.join(out_dir, f'part_{key}.json'), 'w', encoding='utf-8') as f:
            json.dump(res[key], f, ensure_ascii=False)
        print(f'  {key}: {round(time.time() - t1, 1)} с', flush=True)
    win = [today - dt.timedelta(days=k) for k in range(7, 0, -1)]
    part('search', lambda: EX.series_search(7, today))
    part('search_total', lambda: totals(win))
    part('go', lambda: EX.series_go(7, today))
    part('gharchive', lambda: EX.series_gharchive(7, today))
    part('usgs', lambda: EX.series_usgs(today, days=7))
    part('osm', lambda: osm_window(t_end))
    part('drift_search', lambda: EX.series_search(EX.FIT_DAYS, LAST_FIT + dt.timedelta(days=1)))
    part('drift_total', lambda: totals([LAST_FIT - dt.timedelta(days=k) for k in range(EX.FIT_DAYS - 1, -1, -1)]))
    return res


# ───────────── оценка
def search_ok(count, flag):
    """Полнота счёта поиска: счёт есть и incomplete_results ложно (в разведке так у всех суток)."""
    return count is not None and flag is False


def actual_series(act_dir):
    """Счёта окна из вывода collect; ряд без данных — пустой словарь. Правила полноты (как у всех суток подгонки разведки): поиск — флаг
    incomplete_results ложен; Go — в сутках 24 часовых ключа; GH Archive — 24 файла часа. Иначе сутки — «нет данных»."""
    def part(k):
        p = os.path.join(act_dir, f'part_{k}.json')
        d = load(p) if os.path.exists(p) else dict(error='нет файла')
        return None if isinstance(d, dict) and 'error' in d else d
    a = collections.defaultdict(dict)
    s = part('search')
    for name, rows in (s or {}).items():
        a[f'github:{name}'] = {r['date']: r['count'] for r in rows if search_ok(r['count'], r.get('flag'))}
    for r in part('search_total') or []:
        if search_ok(r['prs'], r.get('prs_flag')):
            a['github:pr_total'][r['date']] = r['prs']
        if search_ok(r['issues'], r.get('issues_flag')):
            a['github:issues_total'][r['date']] = r['issues']
    g = part('go')
    if g:
        gd, hrs = collections.Counter(), collections.defaultdict(set)
        for k, c in g['hourly'].items():
            gd[k[:10]] += c
            hrs[k[:10]].add(k[11:13])
        a['go:versions_per_day'] = {d.isoformat(): gd[d.isoformat()] for d in WINDOW if len(hrs[d.isoformat()]) == 24}
    for r in part('gharchive') or []:
        if r.get('hours') == 24:
            a['gharchive:bytes_per_day'][r['date']] = r['bytes_day']
    return a, part


def trend_score(tp, act_s):
    """T: средний log(y + 1) окна минус подогнанный уровень 01.12 (L_last); держится, если сдвиг в заявленную сторону больше Z_T·ст. ош."""
    days = [d.isoformat() for d in WINDOW]
    if any(d not in act_s for d in days):
        return dict(holds=None, why='в окне нет всех суток')
    diff = mean([l1p(act_s[d]) for d in days]) - tp['L_last']
    return dict(diff=diff, z=(diff / tp['se_diff'] if tp['se_diff'] > 0 else None), holds=bool(tp['direction'] * diff > Z_T * tp['se_diff']))


def weekly_score(wp, b_week, act_s):
    days = [d.isoformat() for d in WINDOW]
    if any(d not in act_s for d in days):
        return dict(holds=None, why='в окне нет всех суток')
    ly = [l1p(act_s[d]) for d in days]
    t = [(d - WINDOW[0]).days for d in WINDOW]
    m, tb = mean(ly), mean(t)
    r = [v - m - b_week * (ti - tb) / 7.0 for v, ti in zip(ly, t)]
    w = [wp['profile'][d] for d in days]
    ss_r, ss_rw = sum(x * x for x in r), sum((x - y) ** 2 for x, y in zip(r, w))
    return dict(ss_r=ss_r, ss_r_minus_profile=ss_rw, holds=bool(ss_rw < ss_r))


def coverage(fc, act_s):
    cells = []
    for d, r in fc.items():
        y = act_s.get(d)
        if y is None:
            cells.append(dict(date=d, actual=None))
            continue
        cells.append(dict(date=d, actual=y, point=r['point'], in80=bool(r['pi80'][0] <= y <= r['pi80'][1]),
                          in95=bool(r['pi95'][0] <= y <= r['pi95'][1]), above95=bool(y > r['pi95'][1])))
    return cells


def mae_log(pairs):
    return mean([abs(l1p(y) - l1p(f)) for y, f in pairs]) if pairs else None


def drift(ref_rows, new_rows):
    """Сдвиг счёта прошлых суток между снимком разведки (02.12) и снимком оценки: log((y₁ + 1)/(y₀ + 1)) по возрасту на 02.12."""
    old = dict(ref_rows)
    out = collections.defaultdict(list)
    for d, y1 in new_rows:
        if d in old and y1 is not None:
            lag = (LAST_FIT - dt.date.fromisoformat(d)).days + 1
            grp = '1-7' if lag <= 7 else ('8-28' if lag <= 28 else '29-56')
            out[grp].append(l1p(y1) - l1p(old[d]))
    return {g: dict(n=len(v), median=statistics.median(v), min=min(v), max=max(v)) for g, v in out.items() if v}


def main_rule(e, rs):
    """Главная мера линии против опоры refsim: доля провалов окна выше REF_Q-го процентиля миров «все верны» — «поиск обманулся
    сильнее шума»; доля миров с долей не меньше наблюдённой — описательно."""
    if not rs or e.get('fail_share') is None or not rs['true']['shares']:
        return dict(verdict='не определено', why='нет оценённых закономерностей или опоры')
    sh = np.array(rs['true']['shares'])
    q = float(np.quantile(sh, REF_Q))
    return dict(observed=e['fail_share'], q=q, share_worlds_ge=float((sh >= e['fail_share']).mean()),
                verdict=('поиск обманулся сильнее шума' if e['fail_share'] > q else 'не отличить от шума'))


def score(reg_json, act_dir, frozen, probe2, out_json):
    reg = load(reg_json)
    series = frozen_series(frozen, probe2)
    act, part = actual_series(act_dir)
    out = dict(window=reg['window'], series={}, patterns=[])
    n80 = n95 = ncell = nmiss = 0
    for name, s in reg['series'].items():
        a = act.get(name, {})
        cells = coverage(s['forecast'], a)
        ok = [c for c in cells if c['actual'] is not None]
        n80 += sum(c['in80'] for c in ok)
        n95 += sum(c['in95'] for c in ok)
        ncell += len(ok)
        nmiss += len(cells) - len(ok)
        bl = s['baselines']
        mae = {k: mae_log([(c['actual'], (c['point'] if k == 'model' else bl[c['date']][k])) for c in ok]) for k in ('model', 'B1', 'B2', 'B3')}
        ts, ws = trend_score(s['trend'], a), weekly_score(s['weekly'], s['trend']['b_week'], a)
        out['series'][name] = dict(cells=cells, mae_log=mae, trend=ts, weekly=ws)
    for p in reg['patterns']:
        q = dict(p)
        if p['kind'] in ('T', 'W'):
            q.update(out['series'][p['series']]['trend' if p['kind'] == 'T' else 'weekly'])
        elif p['kind'] == 'O':
            o = part('osm')
            if o and o.get('bands'):
                s1, se1, m1 = osm_fit(o['bands'])
                q.update(slope=s1, se=se1, bands=m1, holds=bool(p['direction'] * (s1 + 1.0) > Z95 * se1))
            else:
                q.update(holds=None, why='нет вывода OSM')
        else:
            q.update(holds=None, why='оценивается позже: режим score_u после 04.01.2027')
        out['patterns'].append(q)
    u = part('usgs')
    if u:
        w = reg['usgs']['week']
        out['usgs_week'] = dict(m45=u['m45'], in80=bool(w['pi80'][0] <= u['m45'] <= w['pi80'][1]), in95=bool(w['pi95'][0] <= u['m45'] <= w['pi95'][1]),
                                b_week=u['b_value'])
    dr = {}
    ds, dtot = part('drift_search'), part('drift_total')
    for name, rows in (ds or {}).items():
        dr[f'github:{name}'] = drift(series[f'github:{name}'], [(r['date'], r['count'] if search_ok(r['count'], r.get('flag')) else None) for r in rows])
    if dtot:
        dr['github:pr_total'] = drift(series['github:pr_total'], [(r['date'], r['prs'] if search_ok(r['prs'], r.get('prs_flag')) else None) for r in dtot])
        dr['github:issues_total'] = drift(series['github:issues_total'],
                                          [(r['date'], r['issues'] if search_ok(r['issues'], r.get('issues_flag')) else None) for r in dtot])
    out['drift'] = dr
    bk = kind_summary(out['patterns'], scored=True)
    wk = bk['W']
    out['summary'] = dict(cells=ncell, missing=nmiss, in80=n80, in95=n95, cov80=(n80 / ncell if ncell else None), cov95=(n95 / ncell if ncell else None),
                          by_kind=bk, meta=part('meta'),
                          # E2 (калибровка): доля проваленных проверяемых W ≤ 0,25 — определена, если оценено не меньше половины проверяемых W
                          refsim_rule=main_rule(bk['окно (T + W)'], reg.get('refsim')),
                          e2_defined=bool(wk['testable'] and wk['scored'] * 2 >= wk['testable']),
                          e2_outcome=(int(wk['fail_share'] <= 0.25) if wk['testable'] and wk['scored'] * 2 >= wk['testable'] else None))
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    s = out['summary']
    print(f"покрытие: клеток {s['cells']} (нет данных {s['missing']}); в 80 % — {s['in80']}, в 95 % — {s['in95']}")
    for p in out['patterns']:
        if p['testable']:
            print(f"{p['id']}: держится {p.get('holds')} (мощность {p['power']:.4f})")
    for kind, e in s['by_kind'].items():
        print(f"{kind}: проверяемо {e['testable']}, оценено {e['scored']}, провалились {e['failed']} {e['failed_ids']}; доля {e['fail_share']} "
              f"(Уилсон 95 % {e['wilson95']}, закономерности зависимы — интервал узок); ожидалось при всех верных {e['expected_fail_share_if_all_true_scored']}")
    print(f"главная мера против миров «все верны»: {s['refsim_rule']}")
    print(f"E2: определено {s['e2_defined']}, исход {s['e2_outcome']}")
    return out


def score_u(reg_json, u30_json, out_json):
    reg, u = load(reg_json), load(u30_json)
    b, n = u['b_value'], u['m45']
    lo = b - Z95 * b / math.sqrt(n)
    out = dict(b=b, n=n, lower=lo, holds=bool(lo > 1.0), power=reg['usgs']['b']['power'], testable=reg['usgs']['b']['testable'])
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"U: b = {b} при n = {n}; нижняя граница {lo:.4f}; держится {out['holds']}")
    return out


def usgs30(today, out_json, now=None):
    now = now or dt.datetime.now(dt.timezone.utc)
    if today != U_END:
        raise SystemExit(f'окно U зарегистрировано до {U_END}')
    if now < dt.datetime.combine(today, dt.time(), dt.timezone.utc) + dt.timedelta(hours=48):
        raise SystemExit('рано: каталогу нужно 48 ч после конца окна')
    r = EX.series_usgs(today, days=U_DAYS)
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    print(f"USGS 30 сут до {today}: M ≥ 4,5 — {r['m45']}, b = {r['b_value']} ± {r['b_se']}")
    return r


# ───────────── хеши регистрации
def sha(p):
    with open(p, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def main(a):
    mode = a[0]
    if mode == 'register':
        register(a[1], a[2], a[3], int(a[a.index('--worlds') + 1]) if '--worlds' in a else 200)
    elif mode == 'collect':
        collect(dt.date.fromisoformat(a[1]), a[2])
    elif mode == 'score':
        score(a[1], a[2], a[3], a[4], a[5])
    elif mode == 'usgs30':
        usgs30(dt.date.fromisoformat(a[1]), a[2])
    elif mode == 'score_u':
        score_u(a[1], a[2], a[3])
    elif mode == 'hashes':
        with open(a[1], 'w', encoding='utf-8') as f:
            json.dump({p: sha(p) for p in a[2:]}, f, ensure_ascii=False, indent=1)
    elif mode == 'check':
        h = load(a[1])
        bad = [p for p, v in h.items() if not os.path.exists(p) or sha(p) != v]
        print(f'хеши: файлов {len(h)}, расхождений {len(bad)} {bad}')
        return 1 if bad else 0
    else:
        raise SystemExit(__doc__)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
