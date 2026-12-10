#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STREAMS-01: разведка открытых потоков и предсказания на следующую неделю (слово автора 02.12.2026; journal/DECISIONS.md).
Счёт — на раннере GitHub Actions. В вывод — только счёта и подгонки; логины, пути модулей и ники не пишутся.
Ряды:
  A. GitHub Search, дневные счёта (без ключа, ≤ 10 запросов в минуту): PR из веток с префиксами ИИ-агентов (head:claude, head:codex,
     head:copilot, head:cursor, head:devin, head:jules), PR ботов Dependabot и Renovate — за DAYS_SEARCH суток; общие PR и задачи — за 120
     суток из пробы 2 (gha_out/stream_probe2/volume.json), если она есть, иначе — заново.
  B. Индекс модулей Go (index.golang.org): число новых версий по часам за DAYS_GO суток; доля псевдоверсий; распределение числа версий
     на модуль (модуль — по хешу пути, сам путь не пишется).
  C. OSM: минутные правки — выборка (каждые 15 мин за 7 суток); узлы create/modify по часу UTC и полосам долготы 15°.
  D. USGS: землетрясения M ≥ 2,5 за 365 суток (FDSN): b-значение Гутенберга — Рихтера (оценка Аки при Mc = 4,5), недельные счёта M ≥ 4,5.
  E. GH Archive: размер файла часа (HEAD) за 60 суток.
Модель дневного ряда: log(y + 1) = a + b·t + сдвиг дня недели, МНК по последним FIT_DAYS суткам; интервалы предсказания — квантили
остатков (80 % и 95 %) поверх тренда. Контроль: та же подгонка на ряду с перемешанными днями (200 перестановок) — сила недельного
эффекта (F) против перемешанного ряда; «недельный цикл» без превышения над перемешанным не читается.
Предсказания — на 7 суток после последних полных суток данных; пишутся в predictions.json (регистрация — коммитом до прихода данных).
  python3 explore.py OUT_DIR [--days-search 56] [--days-go 70] [--fast]"""
import collections
import datetime as dt
import gzip
import hashlib
import io
import json
import math
import os
import random
import re
import sys
import time
import urllib.parse
import urllib.request

import numpy as np

UA = {'User-Agent': 'neu-research-probe/1.0 (open-data study; GitHub Actions)'}
AGENT_PREFIXES = ('claude', 'codex', 'copilot', 'cursor', 'devin', 'jules')
BOTS = ('dependabot', 'renovate')
FIT_DAYS = 56
SEED = 20261202
LEVELS = (0.80, 0.95)


def http(url, timeout=60, method='GET', accept=None):
    h = dict(UA)
    if accept:
        h['Accept'] = accept
    req = urllib.request.Request(url, headers=h, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, (b'' if method == 'HEAD' else r.read()), r.headers


def search_count(q):
    url = 'https://api.github.com/search/issues?per_page=1&q=' + urllib.parse.quote(q, safe=':+/')
    for attempt in range(4):
        try:
            _, body, _ = http(url, accept='application/vnd.github+json')
            d = json.loads(body)
            return d.get('total_count'), bool(d.get('incomplete_results'))
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                time.sleep(40 * (attempt + 1))
                continue
            return None, f'HTTP {e.code}'
        except Exception as e:                                   # noqa: BLE001
            time.sleep(5)
            err = type(e).__name__
    return None, 'предел'


# ───────────── модель дневного ряда и контроль перемешиванием
def design(n, dows):
    X = np.zeros((n, 8))
    X[:, 0] = 1.0
    X[:, 1] = np.arange(n) / 7.0
    for i, w in enumerate(dows):
        if w > 0:
            X[i, 1 + w] = 1.0
    return X


def fit(y, dows):
    ly = np.log(np.asarray(y, float) + 1.0)
    X = design(len(ly), dows)
    beta, *_ = np.linalg.lstsq(X, ly, rcond=None)
    res = ly - X @ beta
    # F недельного эффекта: модель с днями недели против модели только с трендом
    X0 = X[:, :2]
    b0, *_ = np.linalg.lstsq(X0, ly, rcond=None)
    rss0, rss1 = float(np.sum((ly - X0 @ b0) ** 2)), float(np.sum(res ** 2))
    df1, df2 = 6, len(ly) - 8
    F = ((rss0 - rss1) / df1) / (rss1 / df2) if rss1 > 0 and df2 > 0 else float('nan')
    return beta, res, F


def daily_model(dates, y, horizon=8):
    """dates — ISO-даты по порядку, y — счёта. Подгонка по последним FIT_DAYS; предсказание на horizon суток вперёд."""
    d0 = [dt.date.fromisoformat(x) for x in dates][-FIT_DAYS:]
    yy = list(y)[-FIT_DAYS:]
    dows = [x.weekday() for x in d0]
    beta, res, F = fit(yy, dows)
    g = random.Random(SEED)
    Fs = []
    for _ in range(200):
        p = list(range(len(yy)))
        g.shuffle(p)
        Fs.append(fit([yy[i] for i in p], dows)[2])
    p_perm = (1 + sum(1 for f in Fs if f >= F)) / (1 + len(Fs))
    out = []
    last = d0[-1]
    n = len(yy)
    for k in range(1, horizon + 1):
        d = last + dt.timedelta(days=k)
        x = np.zeros(8)
        x[0], x[1] = 1.0, (n - 1 + k) / 7.0
        if d.weekday() > 0:
            x[1 + d.weekday()] = 1.0
        mu = float(x @ beta)
        row = dict(date=d.isoformat(), point=round(math.exp(mu) - 1, 1))
        for lv in LEVELS:
            lo, hi = np.quantile(res, [(1 - lv) / 2, (1 + lv) / 2])
            row[f'pi{int(lv * 100)}'] = [round(max(0.0, math.exp(mu + lo) - 1), 1), round(math.exp(mu + hi) - 1, 1)]
        out.append(row)
    return dict(n_fit=n, weekly_growth=round(float(math.exp(beta[1]) - 1), 4), F_weekday=round(F, 3), p_perm_weekday=round(p_perm, 4),
                resid_sd=round(float(np.std(res, ddof=8)), 4), forecast=out)


# ───────────── A. GitHub Search
def series_search(days, today):
    out = {}
    queries = {f'agent:{p}': f'is:pr head:{p}' for p in AGENT_PREFIXES}
    queries.update({f'bot:{b}': f'is:pr author:app/{b}' for b in BOTS})
    for name, q in queries.items():
        rows = []
        for k in range(days, 0, -1):
            d = today - dt.timedelta(days=k)
            c, flag = search_count(f'{q} created:{d.isoformat()}')
            rows.append(dict(date=d.isoformat(), count=c, flag=flag))
            time.sleep(6.5)
        out[name] = rows
        print(f'  {name}: последние сутки {rows[-1]}', flush=True)
    return out


# ───────────── B. Go
def series_go(days, today):
    since = dt.datetime.combine(today - dt.timedelta(days=days), dt.time(), dt.timezone.utc)
    end = dt.datetime.combine(today, dt.time(), dt.timezone.utc)
    hourly = collections.Counter()
    per_mod = collections.Counter()
    pseudo = tagged = 0
    t = since
    req_n = 0
    while t < end:
        url = 'https://index.golang.org/index?limit=2000&since=' + t.strftime('%Y-%m-%dT%H:%M:%S.%fZ')
        try:
            _, body, _ = http(url, timeout=90)
        except Exception as e:                                   # noqa: BLE001
            print(f'  Go: сбой {type(e).__name__} на {t}', flush=True)
            time.sleep(10)
            req_n += 1
            if req_n > 6000:
                break
            continue
        req_n += 1
        last = None
        n = 0
        for ln in body.decode('utf-8', 'replace').splitlines():
            try:
                r = json.loads(ln)
            except json.JSONDecodeError:
                continue
            ts = r.get('Timestamp', '')
            tt = dt.datetime.fromisoformat(ts.replace('Z', '+00:00'))
            if tt >= end:
                last = tt
                break
            n += 1
            hourly[tt.strftime('%Y-%m-%dT%H')] += 1
            per_mod[hashlib.sha256(r.get('Path', '').encode()).hexdigest()[:16]] += 1
            v = r.get('Version', '')
            if re.search(r'-\d{14}-[0-9a-f]{12}$', v):
                pseudo += 1
            else:
                tagged += 1
            last = tt
        if not n or last is None or last <= t:
            break
        t = last
        if req_n > 6000:
            break
    counts = np.array(sorted(per_mod.values()))
    tail = {}
    if len(counts) > 100:
        for k in (1, 2, 5, 10, 20, 50, 100):
            tail[str(k)] = int((counts >= k).sum())
    return dict(requests=req_n, versions=int(sum(hourly.values())), modules=len(per_mod), pseudo=pseudo, tagged=tagged,
                hourly=dict(sorted(hourly.items())), ccdf_versions_per_module=tail)


# ───────────── C. OSM
def series_osm(days=7, step_min=15):
    _, body, _ = http('https://planet.openstreetmap.org/replication/minute/state.txt')
    st = dict(ln.split('=', 1) for ln in body.decode().splitlines() if '=' in ln and not ln.startswith('#'))
    seq_now = int(st['sequenceNumber'])
    grid = collections.Counter()
    files = 0
    for k in range(0, days * 24 * 60, step_min):
        s = f'{seq_now - k:09d}'
        try:
            _, b, _ = http(f'https://planet.openstreetmap.org/replication/minute/{s[:3]}/{s[3:6]}/{s[6:]}.osc.gz', timeout=60)
        except Exception:                                        # noqa: BLE001
            continue
        txt = gzip.decompress(b).decode('utf-8', 'replace')
        files += 1
        for blk in re.findall(r'<(?:create|modify)>(.*?)</(?:create|modify)>', txt, re.S):
            for ts, lon in re.findall(r'<node\b[^>]*?timestamp="([^"]+)"[^>]*?lon="([-0-9.]+)"', blk):
                try:
                    h = int(ts[11:13])
                    band = int((float(lon) + 180) // 15)
                except ValueError:
                    continue
                grid[f'{band}:{h}'] += 1
    # пик часа по полосам долготы и наклон «час пика ~ долгота»
    peaks = {}
    for band in range(24):
        v = [grid.get(f'{band}:{h}', 0) for h in range(24)]
        tot = sum(v)
        if tot >= 2000:
            ang = np.angle(sum(c * np.exp(2j * np.pi * h / 24) for h, c in enumerate(v)))
            peaks[band] = dict(nodes=tot, peak_hour_utc=round(float((ang % (2 * np.pi)) * 24 / (2 * np.pi)), 2))
    slope = None
    if len(peaks) >= 4:
        lon_c = np.array([-180 + 15 * b + 7.5 for b in peaks])
        ph = np.unwrap(np.array([peaks[b]['peak_hour_utc'] for b in peaks]) * 2 * np.pi / 24) * 24 / (2 * np.pi)
        slope = round(float(np.polyfit(lon_c, ph, 1)[0] * 15), 3)
    return dict(files=files, bands=peaks, slope_hours_per_15deg=slope, note='ожидание по местному времени: −1 ч на 15° к востоку')


# ───────────── D. USGS
def series_usgs(today, days=365):
    """M ≥ 4,5 за days суток четырьмя запросами по ≈ 91 сутки (запуск 46808719190 упал на одном запросе M ≥ 2,5 за год: HTTP 400 —
    вероятно, предел числа событий в ответе FDSN; по памяти)."""
    start = (today - dt.timedelta(days=days)).isoformat()
    lines = []
    head = None
    for q in range(4):
        a = today - dt.timedelta(days=days) + dt.timedelta(days=q * (days // 4 + 1))
        b = min(today, a + dt.timedelta(days=days // 4 + 1))
        url = ('https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&orderby=time-asc&minmagnitude=4.5'
               f'&starttime={a.isoformat()}&endtime={b.isoformat()}')
        _, body, _ = http(url, timeout=180)
        ls = body.decode('utf-8', 'replace').splitlines()
        head = head or ls[0]
        lines.extend(ls[1:])
    head = head.split(',')
    it, im = head.index('time'), head.index('mag')
    mags, weeks = [], collections.Counter()
    seen = set()
    for ln in lines:
        if ln in seen:
            continue
        seen.add(ln)
        p = ln.split(',')
        try:
            m = float(p[im])
            t = dt.datetime.fromisoformat(p[it].replace('Z', '+00:00'))
        except (ValueError, IndexError):
            continue
        mags.append(m)
        if m >= 4.5:
            weeks[(t.date() - dt.date.fromisoformat(start)).days // 7] += 1
    mags = np.array(mags)
    mc = 4.5
    sel = mags[mags >= mc]
    b = float(np.log10(np.e) / (sel.mean() - (mc - 0.05))) if len(sel) else float('nan')
    b_se = b / math.sqrt(len(sel)) if len(sel) else float('nan')
    wk = [weeks.get(k, 0) for k in range(days // 7)]
    m_, v_ = float(np.mean(wk)), float(np.var(wk, ddof=1))
    # отрицательное биномиальное по моментам: интервалы для счёта следующей недели
    if v_ > m_:
        r_ = m_ * m_ / (v_ - m_)
        pnb = r_ / (r_ + m_)
        from math import lgamma, exp, log
        pmf = [exp(lgamma(k + r_) - lgamma(r_) - lgamma(k + 1) + r_ * log(pnb) + k * log(1 - pnb)) for k in range(0, 2000)]
    else:
        from math import exp, lgamma, log
        pmf = [exp(-m_ + k * log(m_) - lgamma(k + 1)) for k in range(0, 2000)]
    cdf = np.cumsum(pmf)
    pi = {f'pi{int(lv * 100)}': [int(np.searchsorted(cdf, (1 - lv) / 2)), int(np.searchsorted(cdf, (1 + lv) / 2))] for lv in LEVELS}
    return dict(events_m45_query=int(len(mags)), m45=int(len(sel)), b_value=round(b, 4), b_se=round(b_se, 4), week_mean=round(m_, 2), week_var=round(v_, 2),
                forecast_next_week_m45=dict(point=round(m_, 1), **pi), note='положительный контроль: b ≈ 1 (Гутенберг — Рихтер)')


# ───────────── E. GH Archive
def series_gharchive(days, today):
    rows = []
    for k in range(days, 0, -1):
        d = today - dt.timedelta(days=k)
        sz = []
        for h in range(24):
            try:
                _, _, hd = http(f'https://data.gharchive.org/{d:%Y-%m-%d}-{h}.json.gz', method='HEAD', timeout=30)
                sz.append(int(hd.get('Content-Length') or 0))
            except Exception:                                    # noqa: BLE001
                pass
            time.sleep(0.02)
        rows.append(dict(date=d.isoformat(), bytes_day=int(sum(sz)), hours=len(sz)))
    return rows


def main(a):
    out_dir = a[0]
    days_search = int(a[a.index('--days-search') + 1]) if '--days-search' in a else 56
    days_go = int(a[a.index('--days-go') + 1]) if '--days-go' in a else 35
    fast = '--fast' in a
    os.makedirs(out_dir, exist_ok=True)
    t0 = time.time()
    today = dt.datetime.now(dt.timezone.utc).date()
    res = dict(started=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'), today=today.isoformat(), fit_days=FIT_DAYS, seed=SEED)
    def part(key, fn):
        """Часть разведки: сбой одной части не роняет остальные; итог пишется сразу в part_<key>.json (запуск 46808719190
        потерял все ряды из-за сбоя USGS: вывод писался только в конце — ERRORS, STREAMS-01)."""
        print(f'{key}…', flush=True)
        t1 = time.time()
        try:
            res[key] = fn()
        except Exception as e:                                   # noqa: BLE001
            res[key] = dict(error=f'{type(e).__name__}: {str(e)[:300]}')
            print(f'  {key}: сбой {res[key]["error"]}', flush=True)
        json.dump(res[key], open(os.path.join(out_dir, f'part_{key}.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        print(f'  {key}: {round(time.time() - t1, 1)} с', flush=True)
    part('search', lambda: series_search(7 if fast else days_search, today))
    pv = 'gha_out/stream_probe2/volume.json'
    if os.path.exists(pv):
        res['search_total'] = json.load(open(pv, encoding='utf-8'))['search_daily']
    part('usgs', lambda: series_usgs(today))
    part('osm', lambda: series_osm(days=1 if fast else 7))
    part('gharchive', lambda: series_gharchive(7 if fast else 60, today))
    part('go', lambda: series_go(2 if fast else days_go, today))
    # модели и предсказания
    pred = dict(made=res['started'], horizon='7 суток после последних полных суток данных', levels=list(LEVELS), series={})
    def put(name, dates, ys):
        ok = [(d, y) for d, y in zip(dates, ys) if y is not None]
        if len(ok) >= 21:
            pred['series'][name] = daily_model([d for d, _ in ok], [y for _, y in ok])
    for name, rows in (res['search'].items() if 'error' not in res['search'] else []):
        put(f'github:{name}', [r['date'] for r in rows], [r['count'] for r in rows])
    if 'search_total' in res:
        put('github:pr_total', [r['date'] for r in res['search_total']], [r['prs'] for r in res['search_total']])
        put('github:issues_total', [r['date'] for r in res['search_total']], [r['issues'] for r in res['search_total']])
    if 'error' not in res['go']:
        gd = collections.Counter()
        for k, v in res['go']['hourly'].items():
            gd[k[:10]] += v
        days_full = sorted(gd)[1:]                                # первые сутки неполные (начало окна)
        put('go:versions_per_day', days_full, [gd[d] for d in days_full])
    if isinstance(res['gharchive'], list):
        put('gharchive:bytes_per_day', [r['date'] for r in res['gharchive']], [r['bytes_day'] for r in res['gharchive']])
    if 'error' not in res['usgs']:
        pred['usgs_m45_next_week'] = res['usgs']['forecast_next_week_m45']
    if 'error' not in res['osm']:
        pred['osm_slope_hours_per_15deg'] = res['osm']['slope_hours_per_15deg']
    res['seconds'] = round(time.time() - t0, 1)
    json.dump(res, open(os.path.join(out_dir, 'explore.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(pred, open(os.path.join(out_dir, 'predictions.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for name, m in pred['series'].items():
        f = m['forecast']
        print(f"{name}: рост за неделю {m['weekly_growth']:+.2%}; F дня недели {m['F_weekday']} (перестановки p {m['p_perm_weekday']}); "
              f"остаток {m['resid_sd']}; {f[0]['date']}: {f[0]['point']} [80 %: {f[0]['pi80']}]")
    u, o, g = res['usgs'], res['osm'], res['go']
    print('USGS:', u if 'error' in u else f"M ≥ 4,5 — {u['m45']}; b = {u['b_value']} ± {u['b_se']}; неделя: среднее {u['week_mean']}, "
          f"дисперсия {u['week_var']}; прогноз {u['forecast_next_week_m45']}")
    print('OSM:', o if 'error' in o else f"файлов {o['files']}, полос {len(o['bands'])}, наклон часа пика {o['slope_hours_per_15deg']} ч на 15° (ожидание −1)")
    print('Go:', g if 'error' in g else f"запросов {g['requests']}, версий {g['versions']}, модулей {g['modules']}, псевдоверсий {g['pseudo']}, "
          f"ccdf {g['ccdf_versions_per_module']}")
    print(f'всего {res["seconds"]} с')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
