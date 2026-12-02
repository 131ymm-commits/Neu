#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Проверки score.py на заглушках (сети нет): сквозной сухой прогон explore.main → register → collect → score на выдуманном мире,
контроли с известным исходом (верная копия «держится», известная ошибка «не держится»), мощности против Монте-Карло, мутанты оценщика.
  python3 test_score.py"""
import contextlib
import datetime as dt
import gzip
import io
import json
import math
import os
import random
import sys
import tempfile
import time
import urllib.parse

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import explore as EX  # noqa: E402
import score as S  # noqa: E402

CHECKS = []


def check(name, cond, info=''):
    CHECKS.append((name, bool(cond)))
    print(f"{'ок ' if cond else 'ПРОВАЛ'} {name}{(' — ' + str(info)) if info else ''}")


@contextlib.contextmanager
def patched(obj, **kw):
    old = {k: getattr(obj, k) for k in kw}
    for k, v in kw.items():
        setattr(obj, k, v)
    try:
        yield
    finally:
        for k, v in old.items():
            setattr(obj, k, v)


# ───────────── выдуманный мир
SPEC = {   # имя ряда: (уровень log, рост за неделю в log, амплитуда дней недели, шум)
    'agent:claude': (11.5, 0.06, 0.10, 0.04), 'agent:codex': (10.5, -0.015, 0.05, 0.06), 'agent:copilot': (7.0, -0.09, 0.15, 0.10),
    'agent:cursor': (9.6, 0.0, 0.10, 0.10), 'agent:devin': (8.0, 0.30, 0.0, 0.03), 'agent:jules': (3.0, -0.5, 0.0, 1.0),
    'bot:dependabot': (11.4, 0.0, 0.5, 0.2), 'bot:renovate': (10.1, 0.0, 0.3, 0.15)}
EFF = [0.0, 0.05, 0.08, 0.04, -0.05, -0.55, -0.45]          # форма дней недели (пн … вс), масштабируется амплитудой


def value(level, g, amp, sd, day, t0, rng):
    t = (day - dt.date(2026, 12, 1)).days                        # уровень — на 01.12, последние сутки подгонки
    return max(0, int(round(math.exp(level + g * t / 7.0 + amp * EFF[day.weekday()] / 0.55 + rng.gauss(0, sd)) - 1)))


def world(seed=1):
    rng = random.Random(seed)
    t0 = dt.date(2026, 8, 4)
    days120 = [t0 + dt.timedelta(days=k) for k in range(120)]                 # 04.08 … 01.12
    w = dict(t0=t0, rng=rng, search={}, total=[], go_daily={}, gharchive=[])
    for name, (lv, g, amp, sd) in SPEC.items():
        w['search'][name] = [(d, value(lv, g, amp, sd, d, t0, rng)) for d in days120]
    for d in days120:
        w['total'].append(dict(date=d.isoformat(), prs=value(14.2, 0.045, 0.4, 0.04, d, t0, rng), prs_flag=False,
                               issues=value(12.8, 0.035, 0.3, 0.05, d, t0, rng), issues_flag=False))
    for d in days120:
        w['go_daily'][d] = value(11.2, 0.045, 0.2, 0.15, d, t0, rng)
        w['gharchive'].append((d, value(18.3, -0.11, 0.05, 0.3, d, t0, rng)))
    return w


def stub_search(w):
    def f(days, today):
        out = {}
        for name in SPEC:
            vals = dict(w['search'][name])
            out[name] = [dict(date=(today - dt.timedelta(days=k)).isoformat(), count=vals[today - dt.timedelta(days=k)], flag=False)
                         for k in range(days, 0, -1)]
        return out
    return f


def stub_go(w):
    def f(days, today):
        hourly = {}
        for k in range(days, 0, -1):
            d = today - dt.timedelta(days=k)
            c = w['go_daily'][d]
            for h in range(24):
                hourly[f'{d.isoformat()}T{h:02d}'] = c // 24 + (1 if h < c % 24 else 0)
        return dict(requests=1, versions=sum(hourly.values()), modules=1, pseudo=0, tagged=0, hourly=hourly, ccdf_versions_per_module={})
    return f


def stub_gharchive(w):
    def f(days, today):
        vals = dict(w['gharchive'])
        return [dict(date=(today - dt.timedelta(days=k)).isoformat(), bytes_day=vals[today - dt.timedelta(days=k)], hours=24) for k in range(days, 0, -1)]
    return f


def stub_osm(slope=-1.35, noise=0.05, seed=3):
    rng = random.Random(seed)
    bands = {}
    for b in range(1, 23):
        lon = -180 + 15 * b + 7.5
        bands[b] = dict(nodes=5000, peak_hour_utc=round(((13.0 + slope * lon / 15.0 + rng.gauss(0, noise)) % 24), 2))
    s, _, _ = S.osm_fit(bands)
    return dict(files=672, bands=bands, slope_hours_per_15deg=round(s, 3), note='заглушка')


USGS_STUB = dict(events_m45_query=7846, m45=7846, b_value=1.1829, b_se=0.0134, week_mean=150.71, week_var=1539.27,
                 forecast_next_week_m45=dict(point=150.7, pi80=[103, 203], pi95=[83, 236]), note='заглушка')


def run_explore(w, root):
    """Настоящий explore.main на выдуманном мире: сеть подменена функциями-заглушками, запуск 02.12.2026."""
    os.makedirs(os.path.join(root, 'gha_out', 'stream_probe2'), exist_ok=True)
    with open(os.path.join(root, 'gha_out', 'stream_probe2', 'volume.json'), 'w', encoding='utf-8') as f:
        json.dump(dict(search_daily=w['total']), f)
    out = os.path.join(root, 'explore_out')

    class FakeDT(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return dt.datetime(2026, 12, 2, 8, 25, 48, tzinfo=dt.timezone.utc)
    cwd = os.getcwd()
    os.chdir(root)
    try:
        with patched(EX, series_search=stub_search(w), series_usgs=lambda today, days=365: dict(USGS_STUB),
                     series_osm=lambda days=7, step_min=15: stub_osm(), series_gharchive=stub_gharchive(w), series_go=stub_go(w)), \
                patched(EX.dt, datetime=FakeDT), contextlib.redirect_stdout(io.StringIO()):
            EX.main([out])
    finally:
        os.chdir(cwd)
    return out, os.path.join(root, 'gha_out', 'stream_probe2', 'volume.json')


def extend(w, how):
    """Окно 03.12 … 09.12 в выдуманном мире. how: 'model' — тот же процесс; 'flat' — уровень замер на среднем последних 28 суток;
    'stopped' — рост встал 01.12 (уровень 01.12, профиль дней недели прежний); 'antiweek' — профиль дней недели перевёрнут."""
    rng = random.Random(7)
    t0 = w['t0']
    for name, (lv, g, amp, sd) in SPEC.items():
        vals = dict(w['search'][name])
        ref = [vals[dt.date(2026, 12, 1) - dt.timedelta(days=k)] for k in range(28)]
        flat = int(round(math.exp(sum(math.log(v + 1) for v in ref) / 28) - 1))
        for d in S.WINDOW:
            if how == 'model':
                vals[d] = value(lv, g, amp, sd, d, t0, rng)
            elif how == 'flat':
                vals[d] = flat
            elif how == 'stopped':
                vals[d] = max(0, int(round(math.exp(lv + amp * EFF[d.weekday()] / 0.55 + rng.gauss(0, sd * 0.1)) - 1)))
            else:
                vals[d] = value(lv, g, -amp, sd * 0.1, d, t0, rng)
        w['search'][name] = sorted(vals.items())
    return w


def fake_collect(w, act_dir, when):
    totals = {r['date']: r for r in w['total']}
    for d in S.WINDOW:
        totals.setdefault(d.isoformat(), dict(date=d.isoformat(), prs=value(14.2, 0.045, 0.4, 0.04, d, w['t0'], w['rng']), prs_flag=False,
                                              issues=value(12.8, 0.035, 0.3, 0.05, d, w['t0'], w['rng']), issues_flag=False))
        w['go_daily'].setdefault(d, value(11.2, 0.045, 0.2, 0.15, d, w['t0'], w['rng']))
        w['gharchive'].append((d, value(18.3, -0.11, 0.05, 0.3, d, w['t0'], w['rng'])))

    def search_count(q):
        kind, day = ('prs' if q.startswith('is:pr') else 'issues'), q.split('created:')[1]
        return totals[day][kind], False
    with patched(EX, series_search=stub_search(w), search_count=search_count, series_go=stub_go(w), series_gharchive=stub_gharchive(w),
                 series_usgs=lambda today, days=365: dict(USGS_STUB, m45=150, b_value=1.2)), \
            patched(S, osm_window=lambda t_end: stub_osm(slope=-1.35, seed=9)), patched(time, sleep=lambda s: None), \
            contextlib.redirect_stdout(io.StringIO()):
        S.collect(dt.date(2026, 12, 10), act_dir, now=when)


def main():
    # 1. окно
    check('окно: 7 суток, каждый день недели по разу, начало — четверг 03.12', len(S.WINDOW) == 7 and sorted(d.weekday() for d in S.WINDOW) == list(range(7))
          and S.WINDOW[0] == dt.date(2026, 12, 3) and S.WINDOW[0].weekday() == 3)
    # 2. адреса общих запросов совпадают с probe_volume.py
    qs = ['is:pr created:2026-12-03', 'is:issue created:2026-12-09']
    check('адрес запроса общих счётов: quote(safe=":+") = quote(safe=":+/")', all(urllib.parse.quote(q, safe=':+') == urllib.parse.quote(q, safe=':+/') for q in qs))
    with tempfile.TemporaryDirectory() as root:
        w = world()
        out, probe2 = run_explore(w, root)
        reg = S.register(out, probe2, os.path.join(root, 'reg.json'), n_worlds=20)
        check('сухой прогон: explore.main → register воспроизводит модель во всех 12 рядах', reg['summary']['all_models_reproduced'] and len(reg['series']) == 12,
              [k for k, v in reg['series'].items() if not v['model_reproduced']])
        pred = json.load(open(os.path.join(out, 'predictions.json')))
        check('прогнозы окна взяты из predictions.json как есть',
              all(reg['series'][n]['forecast'][d.isoformat()] == next(r for r in pred['series'][n]['forecast'] if r['date'] == d.isoformat())
                  for n in pred['series'] for d in S.WINDOW))
        # мутант: без отбрасывания первых суток Go — воспроизведение должно сломаться
        orig = S.frozen_series

        def mut_frozen(frozen, probe2_):
            r = orig(frozen, probe2_)
            g = json.load(open(os.path.join(frozen, 'part_go.json')))
            import collections
            gd = collections.Counter()
            for k, c in g['hourly'].items():
                gd[k[:10]] += c
            r['go:versions_per_day'] = [(d, gd[d]) for d in sorted(gd)]
            return r
        with patched(S, frozen_series=mut_frozen), contextlib.redirect_stdout(io.StringIO()):
            r2 = S.register(out, probe2, os.path.join(root, 'reg_m.json'), n_worlds=0)
        check('мутант «Go без отброса первых суток» пойман сверкой модели', not r2['series']['go:versions_per_day']['model_reproduced'])
        # 3. закономерности заявлены по правилам
        T = {p['series']: p for p in reg['patterns'] if p['kind'] == 'T'}
        W = {p['series']: p for p in reg['patterns'] if p['kind'] == 'W'}
        check('T заявлен у ряда с сильным ростом (claude) и не заявлен у ровного (cursor)', T['github:agent:claude']['claimed'] and not T['github:agent:cursor']['claimed'])
        check('W не заявлен у ряда без недельного цикла (devin)', not W['github:agent:devin']['claimed'])
        check('W заявлен у ряда с сильным циклом (dependabot)', W['github:bot:dependabot']['claimed'] and W['github:bot:dependabot']['testable'])
        # 4. базовые линии вручную
        fi = S.fit_info(S.frozen_series(out, probe2)['github:agent:claude'])
        bl = reg['series']['github:agent:claude']['baselines']
        thu = [y for d, y in zip(fi['dates'], fi['y']) if d.weekday() == 3][-4:]
        check('B1 = медиана четырёх последних четвергов', bl['2026-12-03']['B1'] == float(sorted(thu)[1] + sorted(thu)[2]) / 2)
        check('B3 = значение 01.12', bl['2026-12-09']['B3'] == float(fi['y'][-1]))
        # 5. сбор: замок времени
        try:
            fake_collect(world(), os.path.join(root, 'early'), dt.datetime(2026, 12, 10, 5, 59, tzinfo=dt.timezone.utc))
            check('сбор 10.12 05:59 UTC запрещён', False)
        except SystemExit:
            check('сбор 10.12 05:59 UTC запрещён', True)
        try:
            S.collect(dt.date(2026, 12, 11), os.path.join(root, 'x'), now=dt.datetime(2026, 12, 12, tzinfo=dt.timezone.utc))
            check('сбор с другим TODAY запрещён', False)
        except SystemExit:
            check('сбор с другим TODAY запрещён', True)
        try:
            S.usgs30(dt.date(2027, 1, 2), os.path.join(root, 'u.json'), now=dt.datetime(2027, 1, 3, 23, tzinfo=dt.timezone.utc))
            check('b за 30 суток раньше 04.01.2027 запрещено', False)
        except SystemExit:
            check('b за 30 суток раньше 04.01.2027 запрещено', True)
        try:
            fake_collect(world(), os.path.join(root, 'early2'), dt.datetime(2026, 12, 11, 23, 59, tzinfo=dt.timezone.utc))
            check('сбор раньше 12.12 00:00 UTC (48 ч после окна) запрещён', False)
        except SystemExit:
            check('сбор раньше 12.12 00:00 UTC (48 ч после окна) запрещён', True)
        when = dt.datetime(2026, 12, 12, 1, tzinfo=dt.timezone.utc)
        # 6. мир «тот же процесс»: заявленные и проверяемые закономерности держатся почти всегда; покрытие считается
        wm = extend(world(), 'model')
        fake_collect(wm, os.path.join(root, 'act_model'), when)
        with contextlib.redirect_stdout(io.StringIO()):
            sm = S.score(os.path.join(root, 'reg.json'), os.path.join(root, 'act_model'), out, probe2, os.path.join(root, 'score_model.json'))
        check('мир «тот же процесс»: 84 клетки, данных хватает', sm['summary']['cells'] == 84 and sm['summary']['missing'] == 0, sm['summary'])
        # знак «формула мощности занижает провалы» (на отобранных закономерностях оценка эффекта завышена): 10 выдуманных миров ×
        # 100 окон; провалов проверяемых T и W рядов поиска больше, чем ждёт формула, хотя бы в 8 мирах из 10
        over, obs_all, exp_all = 0, [], []
        for seed in range(10):
            wq = world(seed + 100)
            with tempfile.TemporaryDirectory() as r2:
                o2, p2 = run_explore(wq, r2)
                with contextlib.redirect_stdout(io.StringIO()):
                    rg = S.register(o2, p2, os.path.join(r2, 'reg.json'), n_worlds=0)
            tw = [p for p in rg['patterns'] if p['testable'] and p['kind'] in ('T', 'W') and p['series'].split(':')[1] in ('agent', 'bot')]
            rng2 = random.Random(seed)
            nf = nn = 0
            for _ in range(100):
                for p in tw:
                    lv, g, amp, sd = SPEC[p['series'].split(':', 1)[1]]
                    a = {d.isoformat(): value(lv, g, amp, sd, d, None, rng2) for d in S.WINDOW}
                    s_ = rg['series'][p['series']]
                    h = (S.trend_score(s_['trend'], a) if p['kind'] == 'T' else S.weekly_score(s_['weekly'], s_['trend']['b_week'], a))['holds']
                    nf += not h
                    nn += 1
            ex_ = sum(1 - p['power'] for p in tw) / len(tw)
            over += nf / nn > ex_
            obs_all.append(nf / nn)
            exp_all.append(ex_)
        check('знак: провалов больше, чем ждёт формула мощности, хотя бы в 8 мирах из 10', over >= 8,
              (over, round(sum(obs_all) / len(obs_all), 4), round(sum(exp_all) / len(exp_all), 4)))
        check('дрейф в мире без дрейфа — ноль', all(abs(g['median']) < 1e-12 for v in sm['drift'].values() for g in v.values()) and len(sm['drift']) == 10)
        rs = reg['refsim']
        check('опора главной меры: 20 миров «все верны» и нулевые миры посчитаны; доля провалов в [0; 0,5]',
              rs and len(rs['true']['shares']) > 0 and 0 <= rs['true']['mean_fail_share'] <= 0.5 and set(rs['null']['by_kind']) == {'T', 'W'},
              (rs['true']['mean_fail_share'], rs['true']['q95'], rs['null']['by_kind']) if rs else None)
        mr = sm['summary']['refsim_rule']
        check('главная мера сравнена с опорой (правило записано в выводе)', mr.get('verdict') in ('поиск обманулся сильнее шума', 'не отличить от шума'), mr)
        mr0 = S.main_rule(dict(fail_share=1.0), rs)
        check('главная мера: все проверяемые провалены — «поиск обманулся сильнее шума»', mr0['verdict'] == 'поиск обманулся сильнее шума', mr0)
        check('O держится: наклон −1,35 в окне', next(p for p in sm['patterns'] if p['kind'] == 'O').get('holds') is True)
        check('U ждёт своего режима', next(p for p in sm['patterns'] if p['kind'] == 'U').get('holds') is None)
        # 7. мир «уровень замер на среднем 4 недель» и мир «рост встал 01.12» (ноль правила T): проверяемые T не держатся
        ws_ = extend(world(), 'stopped')
        fake_collect(ws_, os.path.join(root, 'act_stop'), when)
        with contextlib.redirect_stdout(io.StringIO()):
            sst = S.score(os.path.join(root, 'reg.json'), os.path.join(root, 'act_stop'), out, probe2, os.path.join(root, 'score_stop.json'))
        ts_ = [p for p in sst['patterns'] if p['kind'] == 'T' and p['testable'] and p['series'].split(':')[1] in ('agent', 'bot')]
        check('мир «рост встал 01.12»: все проверяемые T рядов поиска провалены', ts_ and all(p['holds'] is False for p in ts_), [(p['id'], p.get('holds')) for p in ts_])
        wf = extend(world(), 'flat')
        fake_collect(wf, os.path.join(root, 'act_flat'), when)
        with contextlib.redirect_stdout(io.StringIO()):
            sf = S.score(os.path.join(root, 'reg.json'), os.path.join(root, 'act_flat'), out, probe2, os.path.join(root, 'score_flat.json'))
        tf = [p for p in sf['patterns'] if p['kind'] == 'T' and p['testable'] and p['series'].startswith('github:agent') or
              p['kind'] == 'T' and p['testable'] and p['series'].startswith('github:bot')]
        check('мир «уровень замер на среднем 4 недель»: все проверяемые T рядов поиска провалены', tf and all(p['holds'] is False for p in tf), [(p['id'], p.get('holds')) for p in tf])
        # 8. мир «профиль перевёрнут»: проверяемые W рядов поиска провалены
        wa = extend(world(), 'antiweek')
        fake_collect(wa, os.path.join(root, 'act_anti'), when)
        with contextlib.redirect_stdout(io.StringIO()):
            sa = S.score(os.path.join(root, 'reg.json'), os.path.join(root, 'act_anti'), out, probe2, os.path.join(root, 'score_anti.json'))
        wa_ = [p for p in sa['patterns'] if p['kind'] == 'W' and p['testable'] and p['series'].split(':')[1] in ('agent', 'bot')]
        check('мир «профиль перевёрнут»: все проверяемые W рядов поиска провалены', wa_ and all(p['holds'] is False for p in wa_), [(p['id'], p.get('holds')) for p in wa_])
    # 9. покрытие: границы включительно; мутант с открытыми границами пойман
    fc = {'2026-12-03': dict(point=10.0, pi80=[8.0, 12.0], pi95=[6.0, 14.0])}
    c = S.coverage(fc, {'2026-12-03': 12.0})[0]
    check('покрытие: значение на границе — внутри', c['in80'] and c['in95'])
    c2 = S.coverage(fc, {'2026-12-03': 13.0})[0]
    check('покрытие: внутри 95 %, вне 80 % — разные ответы (80 % не по границам 95 %)', (not c2['in80']) and c2['in95'])
    dr = S.drift([(d, 10) for d in ('2026-12-01', '2026-11-25', '2026-11-24', '2026-11-04', '2026-11-03')],
                 [(d, 20) for d in ('2026-12-01', '2026-11-25', '2026-11-24', '2026-11-04', '2026-11-03')])
    check('дрейф: возраст на 02.12 — 01.12 и 25.11 в 1–7, 24.11 и 04.11 в 8–28, 03.11 в 29–56',
          dr['1-7']['n'] == 2 and dr['8-28']['n'] == 2 and dr['29-56']['n'] == 1 and abs(dr['1-7']['median'] - math.log(21 / 11)) < 1e-12)
    # полнота: флаг поиска, неполные сутки Go и GH Archive — «нет данных»
    with tempfile.TemporaryDirectory() as dd:
        rows_s = [dict(date=d.isoformat(), count=5, flag=(d == S.WINDOW[2])) for d in S.WINDOW]
        json.dump({'agent:claude': rows_s}, open(os.path.join(dd, 'part_search.json'), 'w'))
        hourly = {f'{d.isoformat()}T{h:02d}': 1 for d in S.WINDOW for h in range(24) if not (d == S.WINDOW[4] and h == 7)}
        json.dump(dict(hourly=hourly), open(os.path.join(dd, 'part_go.json'), 'w'))
        json.dump([dict(date=d.isoformat(), bytes_day=10, hours=(23 if d == S.WINDOW[1] else 24)) for d in S.WINDOW], open(os.path.join(dd, 'part_gharchive.json'), 'w'))
        aa, _ = S.actual_series(dd)
        check('полнота: сутки с флагом поиска, без часа Go, без файла часа GH Archive — «нет данных»',
              S.WINDOW[2].isoformat() not in aa['github:agent:claude'] and len(aa['github:agent:claude']) == 6
              and S.WINDOW[4].isoformat() not in aa['go:versions_per_day'] and len(aa['go:versions_per_day']) == 6
              and S.WINDOW[1].isoformat() not in aa['gharchive:bytes_per_day'] and len(aa['gharchive:bytes_per_day']) == 6)
    mut = lambda fc_, a: [dict(in80=r['pi80'][0] < a[d] < r['pi80'][1]) for d, r in fc_.items()]  # noqa: E731
    check('мутант «открытые границы» даёт другой ответ на той же заглушке', mut(fc, {'2026-12-03': 12.0})[0]['in80'] != c['in80'])
    # 10. тренд (ноль — «рост встал 01.12»): верная копия держится, известная ошибка — нет; мутант без направления пойман
    tp = dict(direction=-1, se_diff=0.02, L_last=math.log(1001))
    down = {d.isoformat(): 800 for d in S.WINDOW}
    stay = {d.isoformat(): 1000 for d in S.WINDOW}
    check('T: спад при заявленном спаде держится', S.trend_score(tp, down)['holds'] is True)
    check('T: спад при заявленном росте не держится', S.trend_score(dict(tp, direction=1), down)['holds'] is False)
    check('T: уровень остался на 01.12 — не держится ни при заявленном росте, ни при спаде',
          S.trend_score(tp, stay)['holds'] is False and S.trend_score(dict(tp, direction=1), stay)['holds'] is False)
    mut_t = lambda tp_, a: (sum(math.log(a[d.isoformat()] + 1) for d in S.WINDOW) / 7 - tp_['L_last']) > S.Z_T * tp_['se_diff']  # noqa: E731
    check('мутант T «без направления» ошибается на заявленном спаде', mut_t(tp, down) is not True)
    check('T: нет суток — не оценивается', S.trend_score(tp, {})['holds'] is None)
    # 10а. уровень 01.12 и его дисперсия: точный ряд (рост и дни недели без шума) — L_last = a + b·55/7 + Σeff/7; v_last — xᵀ(XᵀX)⁻¹x
    d0 = dt.date(2026, 10, 7)
    eff = [0.0, 0.03, 0.05, 0.02, -0.04, -0.5, -0.4]
    rows = [((d0 + dt.timedelta(days=k)).isoformat(), math.exp(8.0 + 0.05 * k / 7 + eff[(d0 + dt.timedelta(days=k)).weekday()]) - 1) for k in range(56)]
    fi = S.fit_info(rows)
    check('L_last = уровень 01.12, средний по дням недели (сдвиг на сутки ловится)', abs(fi['L_last'] - (8.0 + 0.05 * 55 / 7 + sum(eff) / 7)) < 1e-9,
          (fi['L_last'], 8.0 + 0.05 * 55 / 7 + sum(eff) / 7))
    X = EX.design(56, [(d0 + dt.timedelta(days=k)).weekday() for k in range(56)])
    xl = np.array([1.0, 55 / 7] + [1 / 7] * 6)
    check('v_last = xᵀ(XᵀX)⁻¹x', abs(fi['v_last'] - float(xl @ np.linalg.inv(X.T @ X) @ xl)) < 1e-12)
    rows2 = [((d0 + dt.timedelta(days=k)).isoformat(), math.exp(8.0 + 0.05 * k / 7) - 1) for k in range(56)]
    bl2 = S.baselines(S.fit_info(rows2), S.WINDOW)
    check('B2: точный вынос чистого тренда на 03.12 (индекс n − 1 + k = 57)', abs(bl2['2026-12-03']['B2'] - (math.exp(8.0 + 0.05 * 57 / 7) - 1)) < 1e-6 * math.exp(8.0))
    # 11. недельный цикл: копия профиля держится, перевёрнутый — нет
    prof = [0.1, 0.05, -0.4, -0.3, 0.2, 0.15, 0.2]
    pm = sum(prof) / 7
    prof = [x - pm for x in prof]
    wp = dict(profile={d.isoformat(): x for d, x in zip(S.WINDOW, prof)})
    same = {d.isoformat(): math.exp(9 + x) - 1 for d, x in zip(S.WINDOW, prof)}
    anti = {d.isoformat(): math.exp(9 - x) - 1 for d, x in zip(S.WINDOW, prof)}
    check('W: окно по профилю держится', S.weekly_score(wp, 0.0, same)['holds'] is True)
    check('W: перевёрнутый профиль не держится', S.weekly_score(wp, 0.0, anti)['holds'] is False)
    check('W: тренд внутри окна вычитается (окно по профилю плюс рост 6 %/нед)',
          S.weekly_score(wp, 0.06, {d.isoformat(): math.exp(9 + x + 0.06 * (d - S.WINDOW[0]).days / 7) - 1 for d, x in zip(S.WINDOW, prof)})['ss_r_minus_profile'] < 1e-12)
    # 12. мощности против Монте-Карло (известный знак: формулы — для нормального шума)
    rng = random.Random(11)
    sig, kk = 0.05, 0.9
    ss = (2 * sig * kk) ** 2
    scale = math.sqrt(ss / sum(x * x for x in prof))
    prof2 = [x * scale for x in prof]
    wp2 = dict(profile={d.isoformat(): x for d, x in zip(S.WINDOW, prof2)})
    hits = 0
    for _ in range(4000):
        hits += S.weekly_score(wp2, 0.0, {d.isoformat(): math.exp(9 + x + rng.gauss(0, sig)) - 1 for d, x in zip(S.WINDOW, prof2)})['holds']
    check('мощность W = Φ(k) по Монте-Карло (±0,02)', abs(hits / 4000 - S.phi(kk)) < 0.02, (hits / 4000, S.phi(kk)))
    # мощность T (новое правило): ряд 56 суток + окно 7 суток, шум независимый нормальный. κ ≥ 1 делает формулу консервативной:
    # частота «держится» не ниже средней мощности по формуле (−0,03) и близка к мощности без κ (±0,05)
    rngT = random.Random(13)
    hits = pw = pw_iid = 0
    nT = 600
    for _ in range(nT):
        noise = [rngT.gauss(0, 0.05) for _ in range(64)]

        def valT(k):
            return math.exp(9.0 + 0.04 * k / 7 + 0.2 * EFF[(d0 + dt.timedelta(days=k)).weekday()] / 0.55 + noise[k]) - 1
        fiT = S.fit_info([((d0 + dt.timedelta(days=k)).isoformat(), valT(k)) for k in range(56)])
        tpx = S.trend_pattern(fiT, S.WINDOW)
        hits += S.trend_score(tpx, {d.isoformat(): valT((d - d0).days) for d in S.WINDOW})['holds']
        pw += tpx['power']
        pw_iid += tpx['power_iid']
    check('мощность T: частота «держится» ≥ средней мощности по формуле − 0,03 и ≈ мощности без κ (±0,05)',
          hits / nT >= pw / nT - 0.03 and abs(hits / nT - pw_iid / nT) < 0.05, (round(hits / nT, 4), round(pw / nT, 4), round(pw_iid / nT, 4)))
    check('ст. ош. T без κ = σ·√(1/7 + v_last)', abs(tpx['se_diff_iid'] - fiT['sigma'] * math.sqrt(1 / 7 + fiT['v_last'])) < 1e-12)
    # мощность W при шуме AR(1), ρ = 0,6: частота «держится» ≈ Φ(k) по формуле с wᵀRw (±0,03); при ρ = 0 формула — прежняя √SS/(2σ)
    rhoA, sigA = 0.6, 0.05
    effA = [0.0, 0.02, 0.03, 0.01, -0.02, -0.07, -0.05]
    fiA = dict(beta=[9.0, 0.0] + effA[1:], sigma=sigA, rho=rhoA, rho_used=rhoA)
    wpA = S.weekly_pattern(fiA, 0.005, S.WINDOW)
    wp0 = S.weekly_pattern(dict(fiA, rho=0.0, rho_used=0.0), 0.005, S.WINDOW)
    check('W: при ρ = 0 k = √SS(w)/(2σ)', abs(wp0['k'] - math.sqrt(wp0['ss_profile']) / (2 * sigA)) < 1e-12)
    rngA = random.Random(17)
    hits = 0
    for _ in range(4000):
        e = [rngA.gauss(0, sigA)]
        for _k in range(6):
            e.append(rhoA * e[-1] + math.sqrt(1 - rhoA ** 2) * rngA.gauss(0, sigA))
        hits += S.weekly_score(wpA, 0.0, {d.isoformat(): math.exp(9 + effA[d.weekday()] + e[i]) - 1 for i, d in enumerate(S.WINDOW)})['holds']
    check('мощность W при AR(1) = Φ(k) по Монте-Карло (±0,03)', abs(hits / 4000 - wpA['power']) < 0.03, (hits / 4000, round(wpA['power'], 4), round(wpA['power_iid'], 4)))
    # 13. OSM: точный наклон −1 восстанавливается, ст. ош. ≈ 0; разворот по кругу не ломает
    bands = {b: dict(nodes=1, peak_hour_utc=round((12.0 - (-180 + 15 * b + 7.5) / 15.0) % 24, 6)) for b in range(24)}
    s_, se_, m_ = S.osm_fit(bands)
    check('OSM: наклон −1 через полночь UTC восстановлен', abs(s_ + 1) < 1e-9 and se_ < 1e-9 and m_ == 24, (s_, se_))
    check('OSM: ключи-строки (после json) дают тот же наклон', abs(S.osm_fit({str(k): v for k, v in bands.items()})[0] - s_) < 1e-12)
    # 14. OSM: окно по t_end — explore.series_osm идёт от правки t_end назад шагом 15 мин
    seq_now, t_now = 7000000, dt.datetime(2026, 12, 10, 7, 0, tzinfo=dt.timezone.utc)
    t_end = dt.datetime(2026, 12, 10, tzinfo=dt.timezone.utc)
    asked = []
    empty = gzip.compress(b'<osmChange></osmChange>')

    def fake_http(url, timeout=60, method='GET', accept=None):
        if url.endswith('/minute/state.txt'):
            return 200, f'sequenceNumber={seq_now}\ntimestamp={t_now:%Y-%m-%dT%H\\:%M\\:%SZ}\n'.encode(), {}
        if url.endswith('.state.txt'):
            p = url.split('/minute/')[1].replace('.state.txt', '').replace('/', '')
            ts = t_now - dt.timedelta(minutes=seq_now - int(p))
            return 200, f'sequenceNumber={int(p)}\ntimestamp={ts:%Y-%m-%dT%H\\:%M\\:%SZ}\n'.encode(), {}
        asked.append(int(url.split('/minute/')[1].replace('.osc.gz', '').replace('/', '')))
        return 200, empty, {}
    with patched(EX, http=fake_http):
        r = S.osm_window(t_end, days=1, step_min=15)
    check('OSM: правка t_end найдена (7 ч = 420 правок назад)', r['seq_end'] == seq_now - 420 and r['seq_end_time'] == t_end.isoformat(), r.get('seq_end'))
    check('OSM: опрошены правки от t_end назад, шаг 15, 96 файлов', asked[0] == seq_now - 420 and asked[1] == seq_now - 435 and len(asked) == 96)
    check('OSM: подмена http снята после окна', EX.http is not fake_http)
    # 15. USGS: оценка Аки в explore.series_usgs на выдуманном каталоге (известный знак смещения при непрерывных магнитудах)
    def catalog(b, n, binned, seed):
        g = random.Random(seed)
        lines = ['time,latitude,longitude,depth,mag']
        t = dt.datetime(2026, 1, 1, tzinfo=dt.timezone.utc)
        for i in range(n):
            m = 4.45 + g.expovariate(b * math.log(10)) if binned else 4.5 + g.expovariate(b * math.log(10))
            ms = f'{round(m, 1):.1f}' if binned else f'{m:.2f}'
            lines.append(f'{(t + dt.timedelta(minutes=i)).isoformat().replace("+00:00", "Z")},0,0,10,{ms}')
        return '\n'.join(lines).encode()
    for b_true, binned, sign in ((1.2, True, 0), (1.0, True, 0), (1.2, False, -1)):
        body = catalog(b_true, 20000, binned, int(b_true * 10) + binned)
        calls = []

        def fake_u(url, timeout=60, method='GET', accept=None):
            calls.append(url)
            return 200, (body if len(calls) == 1 else body.split(b'\n', 1)[0]), {}
        with patched(EX, http=fake_u):
            u = EX.series_usgs(dt.date(2027, 1, 1), days=365)
        if sign == 0:
            check(f'USGS: b = {b_true} при шаге 0,1 восстановлено (±3 ст. ош.)', abs(u['b_value'] - b_true) < 3 * u['b_se'], (u['b_value'], u['b_se']))
        else:
            check('USGS: непрерывные магнитуды с поправкой 0,05 занижают b (известный знак)', u['b_value'] < b_true - 3 * u['b_se'], (u['b_value'], b_true))
    # 16. мощность U по формуле против Монте-Карло: b = 1,1829, n = 645
    up = S.usgs_patterns(USGS_STUB)['b']
    g = random.Random(5)
    hits = 0
    n = int(round(up['n_expected']))
    for _ in range(3000):
        ms = [round(4.45 + g.expovariate(1.1829 * math.log(10)), 1) for _ in range(n)]
        bh = math.log10(math.e) / (sum(ms) / n - 4.45)
        hits += (bh - S.Z95 * bh / math.sqrt(n)) > 1
    check('мощность U по формуле = Монте-Карло (±0,01)', abs(hits / 3000 - up['power']) < 0.01, (hits / 3000, round(up['power'], 4)))
    check('U: порог = 1/(1 − 1,96/√n)', abs(up['threshold_at_n_expected'] - 1 / (1 - 1.959963984540054 / math.sqrt(up['n_expected']))) < 1e-12)
    # 18. направление «интервалы заужены» (квантили остатков подгонки без неопределённости параметров): в верно заданном мире
    #     с нормальным шумом покрытие 80 % и 95 % ниже номинала
    rng3 = random.Random(31)
    i80 = i95 = tot = 0
    d0 = dt.date(2026, 10, 7)
    dates = [(d0 + dt.timedelta(days=k)).isoformat() for k in range(56)]
    for _ in range(300):
        noise = [rng3.gauss(0, 0.05) for _ in range(64)]

        def val(k):
            d = d0 + dt.timedelta(days=k)
            return math.exp(9.0 + 0.03 * k / 7 + 0.2 * EFF[d.weekday()] / 0.55 + noise[k]) - 1
        m = EX.daily_model(dates, [val(k) for k in range(56)])
        for r in m['forecast'][1:]:
            v = val((dt.date.fromisoformat(r['date']) - d0).days)
            i80 += r['pi80'][0] <= v <= r['pi80'][1]
            i95 += r['pi95'][0] <= v <= r['pi95'][1]
            tot += 1
    check('направление: в верно заданном мире покрытие ниже номинала (80 % и 95 %)', i80 / tot < 0.8 and i95 / tot < 0.95, (round(i80 / tot, 4), round(i95 / tot, 4), tot))
    # 17. хеши: сверка ловит правку
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, 'a.txt')
        open(p, 'w').write('1')
        h = os.path.join(d, 'h.json')
        S.main(['hashes', h, p])
        with contextlib.redirect_stdout(io.StringIO()):
            ok0 = S.main(['check', h])
        open(p, 'w').write('2')
        with contextlib.redirect_stdout(io.StringIO()):
            ok1 = S.main(['check', h])
        check('хеши: верная копия проходит, правка ловится', ok0 == 0 and ok1 == 1)
    fails = [n for n, ok in CHECKS if not ok]
    print(f'проверок {len(CHECKS)}, провалов {len(fails)}')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
