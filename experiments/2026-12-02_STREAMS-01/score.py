#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STREAMS-01: проверка закономерностей разведки на свежем окне 03.12–09.12.2026 (вес 0; PREDICT-STREAMS-01.md).
Правда — от мира: счёта потоков за окно, которого при регистрации ещё не было. Ряды, подгонки и запросы — тем же кодом explore.py
(импорт, а не копия). Только стандартная библиотека и numpy.
Режимы:
  register FROZEN PROBE2 OUT_JSON  — по замороженным файлам разведки (коммит 07923673): сверка модели с predictions.json, базовые
                                      линии, заявленные закономерности, их проверяемость и мощность. Сеть не трогает.
  collect TODAY OUT_DIR            — счёта окна [TODAY − 7, TODAY) теми же функциями explore.py и повтор окна подгонки (дрейф).
                                      Не раньше TODAY + 6 ч.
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
REF_DAYS = 28                         # тренд: окно сравнения — последние 28 суток подгонки (каждый день недели по 4 раза)
Z_T = 1.6448536269514722              # тренд: сдвиг в заявленную сторону больше 1,645 ст. ош. разности (одна сторона, 0,05)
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
    """Подгонка explore.fit на последних FIT_DAYS сутках; плюс ст. ош. МНК наклона (в explore её нет)."""
    rows = rows[-EX.FIT_DAYS:]
    dates = [dt.date.fromisoformat(d) for d, _ in rows]
    if any((b - a).days != 1 for a, b in zip(dates, dates[1:])):
        raise ValueError('даты подгонки идут не подряд: индекс времени explore.daily_model — номер строки')
    y = [c for _, c in rows]
    dows = [d.weekday() for d in dates]
    beta, res, _ = EX.fit(y, dows)
    n = len(y)
    X = EX.design(n, dows)
    s2 = float(np.sum(res ** 2)) / (n - 8)
    cov = s2 * np.linalg.inv(X.T @ X)
    return dict(dates=dates, y=y, beta=[float(b) for b in beta], n=n, sigma=math.sqrt(s2), se_b=math.sqrt(float(cov[1, 1])))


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
    """Закономерность T: знак недельного тренда. Проверка в окне — средний log(y + 1) окна против последних REF_DAYS суток подгонки."""
    b, se_b, sig = fi['beta'][1], fi['se_b'], fi['sigma']
    t_ref = [(d - fi['dates'][0]).days for d in fi['dates'][-REF_DAYS:]]
    t_win = [(d - fi['dates'][0]).days for d in days]
    delta_w = (mean(t_win) - mean(t_ref)) / 7.0
    se_diff = sig * math.sqrt(1.0 / len(days) + 1.0 / REF_DAYS)
    shift = b * delta_w
    claimed = abs(b) / se_b >= T_CLAIM if se_b > 0 else False
    power = phi(abs(shift) / se_diff - Z_T) if se_diff > 0 else 1.0
    return dict(b_week=b, se_b=se_b, t_b=(b / se_b if se_b > 0 else None), delta_weeks=delta_w, expected_shift=shift, se_diff=se_diff,
                direction=(1 if b > 0 else -1), claimed=claimed, power=power, false_pass_if_null=1.0 - phi(Z_T),
                testable=bool(claimed and power >= POWER_MIN), ref=[fi['dates'][-REF_DAYS].isoformat(), fi['dates'][-1].isoformat()])


def weekly_pattern(fi, p_perm, days):
    """Закономерность W: профиль дней недели. Проверка в окне — вычитание профиля уменьшает разброс окна вокруг его среднего и тренда."""
    w = weekday_profile(fi['beta'], days)
    ss = sum(x * x for x in w)
    k = math.sqrt(ss) / (2.0 * fi['sigma']) if fi['sigma'] > 0 else float('inf')
    claimed = p_perm <= P_PERM_MAX and fi['sigma'] > 0             # ряд без разброса (одни нули) — вырожден, закономерности нет
    return dict(profile={d.isoformat(): x for d, x in zip(days, w)}, ss_profile=ss, k=k, power=phi(k), false_pass_if_null=1.0 - phi(k),
                p_perm=p_perm, claimed=claimed, testable=bool(claimed and phi(k) >= POWER_MIN))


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


def register(frozen, probe2, out_json):
    pred = load(os.path.join(frozen, 'predictions.json'))
    series = frozen_series(frozen, probe2)
    reg = dict(window=[d.isoformat() for d in WINDOW], last_fit=LAST_FIT.isoformat(), ref_days=REF_DAYS, z_trend=Z_T, t_claim=T_CLAIM,
               p_perm_max=P_PERM_MAX, power_min=POWER_MIN, series={}, patterns=[])
    for name, m in pred['series'].items():
        rows = series[name]
        same = json.loads(json.dumps(EX.daily_model([d for d, _ in rows], [y for _, y in rows]))) == m
        fi = fit_info(rows)
        if fi['dates'][-1] != LAST_FIT:
            raise ValueError(f'{name}: последние сутки подгонки {fi["dates"][-1]}, а не {LAST_FIT}')
        fc = {r['date']: r for r in m['forecast']}
        tp, wp = trend_pattern(fi, WINDOW), weekly_pattern(fi, m['p_perm_weekday'], WINDOW)
        reg['series'][name] = dict(model_reproduced=same, n_fit=fi['n'], sigma=fi['sigma'], forecast={d.isoformat(): fc[d.isoformat()] for d in WINDOW},
                                   baselines=baselines(fi, WINDOW), trend=tp, weekly=wp)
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
    tst = [p for p in reg['patterns'] if p['testable']]
    reg['summary'] = dict(claimed=sum(p['claimed'] for p in reg['patterns']), testable=len(tst),
                          expected_fail_share_if_all_true=(mean([1 - p['power'] for p in tst]) if tst else None),
                          expected_pass_share_if_all_null=(mean([p['false_pass_if_null'] for p in tst]) if tst else None),
                          all_models_reproduced=all(s['model_reproduced'] for s in reg['series'].values()))
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(reg, f, ensure_ascii=False, indent=1)
    print(f"модель воспроизведена во всех рядах: {reg['summary']['all_models_reproduced']}")
    for p in reg['patterns']:
        print(f"{p['id']}: заявлена {p['claimed']}, проверяема {p['testable']}, мощность {p['power']:.4f}, ложный проход при нуле {p['false_pass_if_null']:.4f}")
    s = reg['summary']
    print(f"заявлено {s['claimed']}, проверяемо {s['testable']}; ожидаемая доля провалов, если все верны: {s['expected_fail_share_if_all_true']}; "
          f"ожидаемая доля проходов, если все ложны: {s['expected_pass_share_if_all_null']}")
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
    if now < t_end + dt.timedelta(hours=6):
        raise SystemExit(f'рано: {now.isoformat(timespec="seconds")} < {(t_end + dt.timedelta(hours=6)).isoformat()}')
    os.makedirs(out_dir, exist_ok=True)
    res = dict(started=now.isoformat(timespec='seconds'), today=today.isoformat())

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
def actual_series(act_dir):
    """Счёта окна из вывода collect; ряд без данных — пустой словарь."""
    def part(k):
        p = os.path.join(act_dir, f'part_{k}.json')
        d = load(p) if os.path.exists(p) else dict(error='нет файла')
        return None if isinstance(d, dict) and 'error' in d else d
    a = collections.defaultdict(dict)
    s = part('search')
    for name, rows in (s or {}).items():
        a[f'github:{name}'] = {r['date']: r['count'] for r in rows if r['count'] is not None}
    for r in part('search_total') or []:
        if r['prs'] is not None:
            a['github:pr_total'][r['date']] = r['prs']
        if r['issues'] is not None:
            a['github:issues_total'][r['date']] = r['issues']
    g = part('go')
    if g:
        gd = collections.Counter()
        for k, c in g['hourly'].items():
            gd[k[:10]] += c
        a['go:versions_per_day'] = {d.isoformat(): gd[d.isoformat()] for d in WINDOW}
    for r in part('gharchive') or []:
        a['gharchive:bytes_per_day'][r['date']] = r['bytes_day']
    return a, part


def trend_score(tp, act_s, ref_rows):
    days = [d.isoformat() for d in WINDOW]
    if any(d not in act_s for d in days):
        return dict(holds=None, why='в окне нет всех суток')
    diff = mean([l1p(act_s[d]) for d in days]) - mean([l1p(y) for _, y in ref_rows[-REF_DAYS:]])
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
        ts, ws = trend_score(s['trend'], a, series[name]), weekly_score(s['weekly'], s['trend']['b_week'], a)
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
        dr[f'github:{name}'] = drift(series[f'github:{name}'], [(r['date'], r['count']) for r in rows])
    if dtot:
        dr['github:pr_total'] = drift(series['github:pr_total'], [(r['date'], r['prs']) for r in dtot])
        dr['github:issues_total'] = drift(series['github:issues_total'], [(r['date'], r['issues']) for r in dtot])
    out['drift'] = dr
    sc = [p for p in out['patterns'] if p['testable'] and p.get('holds') is not None]
    failed = [p['id'] for p in sc if not p['holds']]
    out['summary'] = dict(cells=ncell, missing=nmiss, in80=n80, in95=n95, cov80=(n80 / ncell if ncell else None), cov95=(n95 / ncell if ncell else None),
                          scored=len(sc), failed=len(failed), failed_ids=failed, fail_share=(len(failed) / len(sc) if sc else None),
                          expected_fail_share_if_all_true=(mean([1 - p['power'] for p in sc]) if sc else None),
                          expected_pass_share_if_all_null=(mean([p['false_pass_if_null'] for p in sc]) if sc else None),
                          not_scored=[p['id'] for p in out['patterns'] if p['testable'] and p.get('holds') is None])
    with open(out_json, 'w', encoding='utf-8') as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    s = out['summary']
    print(f"покрытие: клеток {s['cells']} (нет данных {s['missing']}); в 80 % — {s['in80']}, в 95 % — {s['in95']}")
    for p in out['patterns']:
        if p['testable']:
            print(f"{p['id']}: держится {p.get('holds')} (мощность {p['power']:.4f})")
    print(f"закономерностей оценено {s['scored']}, провалились {s['failed']} {s['failed_ids']}; доля {s['fail_share']}; "
          f"ожидалось при всех верных {s['expected_fail_share_if_all_true']}")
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
        register(a[1], a[2], a[3])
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
