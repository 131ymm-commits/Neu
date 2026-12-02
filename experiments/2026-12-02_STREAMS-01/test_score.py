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
    'agent:cursor': (9.6, 0.0, 0.10, 0.10), 'agent:devin': (8.0, 0.15, 0.0, 0.35), 'agent:jules': (3.0, -0.5, 0.0, 1.0),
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
    """Окно 03.12 … 09.12 и повтор окна подгонки в выдуманном мире. how: 'model' — тот же процесс; 'flat' — уровень замер на опорном
    окне; 'antiweek' — профиль дней недели перевёрнут."""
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
        reg = S.register(out, probe2, os.path.join(root, 'reg.json')) if True else None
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
            r2 = S.register(out, probe2, os.path.join(root, 'reg_m.json'))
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
            check('сбор раньше 10.12 06:00 UTC запрещён', False)
        except SystemExit:
            check('сбор раньше 10.12 06:00 UTC запрещён', True)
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
        when = dt.datetime(2026, 12, 10, 7, tzinfo=dt.timezone.utc)
        # 6. мир «тот же процесс»: заявленные и проверяемые закономерности держатся почти всегда; покрытие считается
        wm = extend(world(), 'model')
        fake_collect(wm, os.path.join(root, 'act_model'), when)
        with contextlib.redirect_stdout(io.StringIO()):
            sm = S.score(os.path.join(root, 'reg.json'), os.path.join(root, 'act_model'), out, probe2, os.path.join(root, 'score_model.json'))
        check('мир «тот же процесс»: 84 клетки, данных хватает', sm['summary']['cells'] == 84 and sm['summary']['missing'] == 0, sm['summary'])
        # тот же процесс, 200 окон: доля провалов проверяемых T и W рядов поиска близка к ожидаемой по мощностям регистрации
        fr = S.frozen_series(out, probe2)
        tw = [p for p in reg['patterns'] if p['testable'] and p['kind'] in ('T', 'W') and p['series'].split(':')[1] in ('agent', 'bot')]
        rng2 = random.Random(21)
        nf = nn = 0
        for _ in range(200):
            for p in tw:
                lv, g, amp, sd = SPEC[p['series'].split(':', 1)[1]]
                a = {d.isoformat(): value(lv, g, amp, sd, d, None, rng2) for d in S.WINDOW}
                s_ = reg['series'][p['series']]
                h = (S.trend_score(s_['trend'], a, fr[p['series']]) if p['kind'] == 'T' else S.weekly_score(s_['weekly'], s_['trend']['b_week'], a))['holds']
                nf += not h
                nn += 1
        ex_ = sum(1 - p['power'] for p in tw) / len(tw)
        check('тот же процесс, 200 окон: доля провалов T и W = ожидаемой по мощностям (±0,05)', abs(nf / nn - ex_) < 0.05, (round(nf / nn, 4), round(ex_, 4), len(tw)))
        check('дрейф в мире без дрейфа — ноль', all(abs(g['median']) < 1e-12 for v in sm['drift'].values() for g in v.values()) and len(sm['drift']) == 10)
        check('O держится: наклон −1,35 в окне', next(p for p in sm['patterns'] if p['kind'] == 'O').get('holds') is True)
        check('U ждёт своего режима', next(p for p in sm['patterns'] if p['kind'] == 'U').get('holds') is None)
        # 7. мир «уровень замер»: проверяемые T не держатся
        wf = extend(world(), 'flat')
        fake_collect(wf, os.path.join(root, 'act_flat'), when)
        with contextlib.redirect_stdout(io.StringIO()):
            sf = S.score(os.path.join(root, 'reg.json'), os.path.join(root, 'act_flat'), out, probe2, os.path.join(root, 'score_flat.json'))
        tf = [p for p in sf['patterns'] if p['kind'] == 'T' and p['testable'] and p['series'].startswith('github:agent') or
              p['kind'] == 'T' and p['testable'] and p['series'].startswith('github:bot')]
        check('мир «уровень замер»: все проверяемые T рядов поиска провалены', tf and all(p['holds'] is False for p in tf), [(p['id'], p.get('holds')) for p in tf])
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
    mut = lambda fc_, a: [dict(in80=r['pi80'][0] < a[d] < r['pi80'][1]) for d, r in fc_.items()]  # noqa: E731
    check('мутант «открытые границы» даёт другой ответ на той же заглушке', mut(fc, {'2026-12-03': 12.0})[0]['in80'] != c['in80'])
    # 10. тренд: верная копия держится, известная ошибка — нет; мутант без направления пойман
    tp = dict(direction=-1, se_diff=0.02)
    ref = [('x', 1000)] * 28
    down = {d.isoformat(): 800 for d in S.WINDOW}
    check('T: спад при заявленном спаде держится', S.trend_score(tp, down, ref)['holds'] is True)
    check('T: спад при заявленном росте не держится', S.trend_score(dict(tp, direction=1), down, ref)['holds'] is False)
    mut_t = lambda tp_, a, r: (sum(math.log(a[d.isoformat()] + 1) for d in S.WINDOW) / 7 - sum(math.log(y + 1) for _, y in r[-28:]) / 28) > S.Z_T * tp_['se_diff']  # noqa: E731
    check('мутант T «без направления» ошибается на заявленном спаде', mut_t(tp, down, ref) is not True)
    check('T: нет суток — не оценивается', S.trend_score(tp, {}, ref)['holds'] is None)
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
    se_diff = sig * math.sqrt(1 / 7 + 1 / 28)
    shift = -0.08
    tp3 = dict(direction=-1, se_diff=se_diff)
    hits = 0
    for _ in range(4000):
        r_ = [('x', math.exp(9 + rng.gauss(0, sig)) - 1) for _ in range(28)]
        a_ = {d.isoformat(): math.exp(9 + shift + rng.gauss(0, sig)) - 1 for d in S.WINDOW}
        hits += S.trend_score(tp3, a_, r_)['holds']
    pw = S.phi(abs(shift) / se_diff - S.Z_T)
    check('мощность T по формуле = Монте-Карло (±0,02)', abs(hits / 4000 - pw) < 0.02, (hits / 4000, round(pw, 4)))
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
    check('мощность U по формуле = Монте-Карло (±0,02)', abs(hits / 3000 - up['power']) < 0.02, (hits / 3000, round(up['power'], 4)))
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
