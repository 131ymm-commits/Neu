#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STREAMS-00, проба 2: объём GH Archive во времени и дневные счёта GitHub Search (только стандартная библиотека; без ключей).
Повод — проба 1 (gha_out/stream_probe/): в часе 2026-12-02-0 всего 2778 событий (3,2 МБ), коммиты в PushEvent пустые, у PR нет
размеров правки; Search API за сутки 01.12.2026 даёт 1 589 369 созданных PR. Вопрос: когда и как изменился поток GH Archive.
1. Размер файла часа (HEAD, Content-Length) — часы 0 и 12 первого и пятнадцатого числа каждого месяца 2015-01 … 2026-12 и каждый час
   последних 14 суток. Размер — только показатель объёма; число событий в файлах здесь не считается.
2. Дневные счёта GitHub Search (total_count) за последние 120 суток: созданные PR и созданные задачи (issues). Без ключа — не больше
   10 запросов в минуту, пауза 6,5 с.
3. Число событий по часам за последние 3 суток — файлы скачиваются целиком (сейчас ≈ 3 МБ на час), считаются события по типам.
В вывод — только счёта и размеры.
  python3 probe_volume.py OUT_JSON"""
import collections
import datetime as dt
import gzip
import io
import json
import sys
import time
import urllib.request

UA = {'User-Agent': 'neu-research-probe/1.0 (open-data study; GitHub Actions)'}


def head_size(url, timeout=30):
    req = urllib.request.Request(url, headers=UA, method='HEAD')
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return int(r.headers.get('Content-Length') or -1), r.status
    except urllib.error.HTTPError as e:
        return None, e.code
    except Exception as e:                                       # noqa: BLE001
        return None, f'{type(e).__name__}'


def gh_name(d, h):
    return f'https://data.gharchive.org/{d:%Y-%m-%d}-{h}.json.gz'


def search_count(q):
    url = 'https://api.github.com/search/issues?per_page=1&q=' + urllib.parse.quote(q, safe=':+')
    req = urllib.request.Request(url, headers=dict(UA, Accept='application/vnd.github+json'))
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.loads(r.read())
                return d.get('total_count'), bool(d.get('incomplete_results'))
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                time.sleep(30 * (attempt + 1))
                continue
            return None, f'HTTP {e.code}'
        except Exception as e:                                   # noqa: BLE001
            return None, type(e).__name__
    return None, 'предел'


def main(a):
    import urllib.parse  # noqa: F401
    t0 = time.time()
    today = dt.datetime.now(dt.timezone.utc).date()
    res = dict(started=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'))
    long_ = []
    for y in range(2015, today.year + 1):
        for mo in range(1, 13):
            for day in (1, 15):
                d = dt.date(y, mo, day)
                if d >= today:
                    continue
                for h in (0, 12):
                    size, st = head_size(gh_name(d, h))
                    long_.append(dict(date=d.isoformat(), hour=h, bytes=size, status=st))
                    time.sleep(0.03)
    res['monthly_heads'] = long_
    recent = []
    for k in range(14, 0, -1):
        d = today - dt.timedelta(days=k)
        for h in range(24):
            size, st = head_size(gh_name(d, h))
            recent.append(dict(date=d.isoformat(), hour=h, bytes=size, status=st))
            time.sleep(0.03)
    res['recent_heads'] = recent
    counts = []
    for k in range(3, 0, -1):
        d = today - dt.timedelta(days=k)
        for h in range(24):
            req = urllib.request.Request(gh_name(d, h), headers=UA)
            row = dict(date=d.isoformat(), hour=h)
            try:
                with urllib.request.urlopen(req, timeout=120) as r:
                    body = r.read()
                types = collections.Counter()
                bots = 0
                for ln in gzip.GzipFile(fileobj=io.BytesIO(body)):
                    try:
                        e = json.loads(ln)
                    except json.JSONDecodeError:
                        continue
                    types[e.get('type')] += 1
                    bots += (e.get('actor') or {}).get('login', '').endswith('[bot]')
                row.update(bytes=len(body), events=sum(types.values()), types=dict(types), bot_events=bots)
            except Exception as e:                               # noqa: BLE001
                row['error'] = f'{type(e).__name__}: {str(e)[:120]}'
            counts.append(row)
    res['recent_counts'] = counts
    daily = []
    for k in range(120, 0, -1):
        d = today - dt.timedelta(days=k)
        pr, inc_pr = search_count(f'is:pr created:{d.isoformat()}')
        time.sleep(6.5)
        iss, inc_iss = search_count(f'is:issue created:{d.isoformat()}')
        time.sleep(6.5)
        daily.append(dict(date=d.isoformat(), prs=pr, prs_flag=inc_pr, issues=iss, issues_flag=inc_iss))
    res['search_daily'] = daily
    res['seconds'] = round(time.time() - t0, 1)
    json.dump(res, open(a[0], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    ok = [r for r in long_ if r['bytes']]
    print(f"HEAD по месяцам: {len(long_)} запросов, с размером {len(ok)}")
    by_year = collections.defaultdict(list)
    for r in ok:
        by_year[r['date'][:4]].append(r['bytes'])
    for y in sorted(by_year):
        v = sorted(by_year[y])
        print(f"  {y}: медиана размера часа {v[len(v) // 2] / 1e6:.1f} МБ (часов {len(v)})")
    rb = [r['bytes'] for r in recent if r['bytes']]
    print(f"последние 14 суток: часов с файлом {len(rb)} из {len(recent)}; медиана {sorted(rb)[len(rb) // 2] / 1e6:.2f} МБ" if rb else 'последние 14 суток: файлов нет')
    ev = [r['events'] for r in counts if 'events' in r]
    print(f"события по часам за 3 суток: часов {len(ev)}, всего событий {sum(ev)}, на час {sum(ev) / max(len(ev), 1):.0f}")
    sd = [r for r in daily if r['prs'] is not None]
    if sd:
        print(f"Search: суток {len(sd)}, PR в сутки от {min(r['prs'] for r in sd)} до {max(r['prs'] for r in sd)}; "
              f"последние: {[(r['date'], r['prs'], r['issues']) for r in sd[-3:]]}")
    print(f'всего {res["seconds"]} с')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
