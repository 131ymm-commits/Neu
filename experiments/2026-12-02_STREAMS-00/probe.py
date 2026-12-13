#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""STREAMS-00: проба открытых потоков данных с раннера GitHub Actions (слово автора 02.12.2026; journal/DECISIONS.md).
Только стандартная библиотека. Для каждого источника: код ответа, объём, свежесть (последняя метка времени), поля записей, время
получения. В вывод идут только сводки и схемы, а не сами записи. Логины — только у учётных записей ботов (оканчиваются на «[bot]»):
это служебные учётные записи; логины людей не пишутся. Предел на источник — 60 с (сеть) и 150 МБ.
GH Archive: один час (последний готовый на момент запуска минус 3 ч) — гистограмма типов событий, ключи полезной нагрузки по типам,
есть ли в PullRequestEvent размеры правки, доли событий ботов, счёт трейлеров «Co-authored-by» с именами ИИ-помощников в сообщениях
коммитов PushEvent (только счёт).
  python3 probe.py OUT_JSON"""
import collections
import datetime as dt
import gzip
import io
import json
import re
import sys
import time
import urllib.request

UA = {'User-Agent': 'neu-research-probe/1.0 (open-data study; GitHub Actions)'}
LIMIT = 150 * 1024 * 1024
AI_TRAILERS = {'claude': re.compile(r'co-authored-by:\s*claude', re.I), 'copilot': re.compile(r'co-authored-by:\s*copilot', re.I),
               'codex': re.compile(r'co-authored-by:\s*(openai\s*)?codex', re.I), 'devin': re.compile(r'co-authored-by:\s*devin', re.I),
               'cursor': re.compile(r'co-authored-by:\s*cursor', re.I), 'gemini': re.compile(r'co-authored-by:\s*gemini', re.I)}


def get(url, timeout=60, limit=LIMIT, method='GET', data=None, headers=None):
    t0 = time.time()
    h = dict(UA)
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h, method=method, data=data)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            body = b'' if method == 'HEAD' else r.read(limit + 1)
            return dict(status=r.status, bytes=len(body), truncated=len(body) > limit, seconds=round(time.time() - t0, 2),
                        headers={k: r.headers.get(k) for k in ('Content-Length', 'Last-Modified', 'Content-Type')}), body
    except Exception as e:                                       # noqa: BLE001 — проба пишет любой сбой как данные
        return dict(status=None, error=f'{type(e).__name__}: {str(e)[:200]}', seconds=round(time.time() - t0, 2)), b''


def keys_of(o, depth=1):
    if not isinstance(o, dict):
        return type(o).__name__
    return sorted(o.keys()) if depth <= 1 else {k: keys_of(v, depth - 1) for k, v in o.items()}


def gharchive():
    now = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=3)
    name = f'{now:%Y-%m-%d}-{now.hour}'
    meta, body = get(f'https://data.gharchive.org/{name}.json.gz', timeout=120)
    out = dict(hour=name, **meta)
    if not body or meta.get('truncated'):
        return out
    types, payload_keys, bots_ev, ev = collections.Counter(), {}, collections.Counter(), 0
    pr_sizes, pr_events, push_commits, trailers = 0, 0, 0, collections.Counter()
    actors_bot, actors_all = set(), set()
    first_t, last_t = None, None
    for ln in gzip.GzipFile(fileobj=io.BytesIO(body)):
        try:
            e = json.loads(ln)
        except json.JSONDecodeError:
            continue
        ev += 1
        t = e.get('type')
        types[t] += 1
        p = e.get('payload') or {}
        if t not in payload_keys:
            payload_keys[t] = keys_of(p)
        ca = e.get('created_at')
        first_t = ca if first_t is None or (ca and ca < first_t) else first_t
        last_t = ca if last_t is None or (ca and ca > last_t) else last_t
        login = (e.get('actor') or {}).get('login') or ''
        actors_all.add(login)
        if login.endswith('[bot]'):
            bots_ev[login] += 1
            actors_bot.add(login)
        if t == 'PullRequestEvent':
            pr_events += 1
            pr = p.get('pull_request') or {}
            if 'additions' in pr or 'changed_files' in pr:
                pr_sizes += 1
            if pr_events == 1:
                out['pull_request_keys'] = keys_of(pr)
        if t == 'PushEvent':
            for c in p.get('commits') or []:
                push_commits += 1
                msg = c.get('message') or ''
                for k, rx in AI_TRAILERS.items():
                    if rx.search(msg):
                        trailers[k] += 1
    out.update(events=ev, first=first_t, last=last_t, types=dict(types.most_common()), payload_keys=payload_keys,
               pr_events=pr_events, pr_with_size_fields=pr_sizes, push_commits=push_commits, ai_trailers=dict(trailers),
               actors=len(actors_all), bot_actors=len(actors_bot), bot_events=sum(bots_ev.values()),
               top_bots=dict(bots_ev.most_common(25)))
    return out


def wikimedia_sse(seconds=20):
    t0 = time.time()
    req = urllib.request.Request('https://stream.wikimedia.org/v2/stream/recentchange', headers=dict(UA, Accept='text/event-stream'))
    types, wikis, n, schema = collections.Counter(), collections.Counter(), 0, None
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            for raw in r:
                if time.time() - t0 > seconds:
                    break
                ln = raw.decode('utf-8', 'replace').strip()
                if not ln.startswith('data:'):
                    continue
                try:
                    d = json.loads(ln[5:])
                except json.JSONDecodeError:
                    continue
                n += 1
                types[d.get('type')] += 1
                wikis[d.get('wiki')] += 1
                schema = schema or keys_of(d)
        return dict(status=200, events=n, seconds=round(time.time() - t0, 1), per_second=round(n / max(time.time() - t0, 1e-9), 1),
                    types=dict(types), top_wikis=dict(wikis.most_common(10)), keys=schema)
    except Exception as e:                                       # noqa: BLE001
        return dict(status=None, error=f'{type(e).__name__}: {str(e)[:200]}', events=n)


def osm():
    meta, body = get('https://planet.openstreetmap.org/replication/minute/state.txt')
    out = dict(state=meta)
    if not body:
        return out
    st = dict(ln.split('=', 1) for ln in body.decode().splitlines() if '=' in ln and not ln.startswith('#'))
    seq = int(st.get('sequenceNumber', '0'))
    out['sequence'], out['timestamp'] = seq, st.get('timestamp', '').replace('\\', '')
    s = f'{seq:09d}'
    m2, b2 = get(f'https://planet.openstreetmap.org/replication/minute/{s[:3]}/{s[3:6]}/{s[6:]}.osc.gz')
    out['diff'] = m2
    if b2:
        txt = gzip.decompress(b2).decode('utf-8', 'replace')
        cnt = collections.Counter()
        for act in ('create', 'modify', 'delete'):
            for blk in re.findall(rf'<{act}>(.*?)</{act}>', txt, re.S):
                for el in ('node', 'way', 'relation'):
                    cnt[f'{act}:{el}'] += len(re.findall(rf'<{el}\b', blk))
        out['counts'] = dict(cnt)
        out['changesets'] = len(set(re.findall(r'changeset="(\d+)"', txt)))
    return out


def simple(name, url, parse=None, method='GET'):
    meta, body = get(url, method=method)
    out = dict(name=name, url=url, **meta)
    if body and parse:
        try:
            out['summary'] = parse(body)
        except Exception as e:                                   # noqa: BLE001
            out['parse_error'] = f'{type(e).__name__}: {str(e)[:200]}'
    return out


def jkeys(b):
    d = json.loads(b)
    return dict(type=type(d).__name__, keys=keys_of(d) if isinstance(d, dict) else None, length=len(d) if isinstance(d, (list, dict)) else None)


def main(a):
    t0 = time.time()
    res = dict(started=dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds'))
    res['gharchive'] = gharchive()
    res['wikimedia_recentchange'] = wikimedia_sse()
    res['osm_minute'] = osm()
    res['sources'] = [
        simple('crates.io дамп БД (HEAD)', 'https://static.crates.io/db-dump.tar.gz', method='HEAD'),
        simple('OSV — список экосистем', 'https://osv-vulnerabilities.storage.googleapis.com/ecosystems.txt',
               lambda b: dict(ecosystems=len(b.decode().split()))),
        simple('OSV — все записи (HEAD)', 'https://osv-vulnerabilities.storage.googleapis.com/all.zip', method='HEAD'),
        simple('deps.dev — пакет requests', 'https://api.deps.dev/v3/systems/pypi/packages/requests',
               lambda b: dict(versions=len(json.loads(b).get('versions', [])))),
        simple('ecosyste.ms — реестры', 'https://packages.ecosyste.ms/api/v1/registries', jkeys),
        simple('Software Heritage — счётчики', 'https://archive.softwareheritage.org/api/1/stat/counters/', jkeys),
        simple('PyPI — RSS обновлений', 'https://pypi.org/rss/updates.xml',
               lambda b: dict(items=b.decode('utf-8', 'replace').count('<item>'), newest=re.findall(r'<pubDate>(.*?)</pubDate>', b.decode('utf-8', 'replace'))[:2])),
        simple('arXiv API — cs.LG новые', 'http://export.arxiv.org/api/query?search_query=cat:cs.LG&sortBy=submittedDate&sortOrder=descending&max_results=5',
               lambda b: dict(published=re.findall(r'<published>(.*?)</published>', b.decode('utf-8', 'replace'))[:5])),
        simple('OpenAlex — работы с 01.11.2026', 'https://api.openalex.org/works?filter=from_publication_date:2026-11-01&per-page=1',
               lambda b: dict(count=json.loads(b).get('meta', {}).get('count'))),
        simple('GDELT 2 — последнее обновление', 'http://data.gdeltproject.org/gdeltv2/lastupdate.txt',
               lambda b: dict(lines=b.decode().strip().splitlines()[:3])),
        simple('USGS — землетрясения за сутки', 'https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/all_day.geojson',
               lambda b: dict(count=len(json.loads(b).get('features', [])))),
        simple('NOAA SWPC — Kp за минуты', 'https://services.swpc.noaa.gov/json/planetary_k_index_1m.json',
               lambda b: dict(rows=len(json.loads(b)), last=json.loads(b)[-1] if json.loads(b) else None)),
        simple('Hacker News — наибольший id', 'https://hacker-news.firebaseio.com/v0/maxitem.json', lambda b: dict(maxitem=json.loads(b))),
        simple('mempool.space — высота блока', 'https://mempool.space/api/blocks/tip/height', lambda b: dict(height=b.decode().strip())),
        simple('RIPEstat — состояние маршрутов AS3333', 'https://stat.ripe.net/data/routing-status/data.json?resource=AS3333', jkeys),
        simple('Wikimedia — дампы (индекс)', 'https://dumps.wikimedia.org/index.json', jkeys),
        simple('Common Crawl — список обходов', 'https://index.commoncrawl.org/collinfo.json',
               lambda b: dict(crawls=len(json.loads(b)), newest=json.loads(b)[0].get('id') if json.loads(b) else None)),
        simple('Bluesky — описание сервера (HTTP)', 'https://public.api.bsky.app/xrpc/com.atproto.server.describeServer', jkeys),
        simple('GitHub API — поиск PR за сутки (без ключа)',
               f'https://api.github.com/search/issues?q=is:pr+created:{(dt.date.today() - dt.timedelta(days=1)).isoformat()}&per_page=1',
               lambda b: dict(total_count=json.loads(b).get('total_count'))),
    ]
    res['seconds'] = round(time.time() - t0, 1)
    json.dump(res, open(a[0], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    g = res['gharchive']
    print(f"GH Archive {g.get('hour')}: код {g.get('status')}, {g.get('bytes')} байт, событий {g.get('events')}, типов {len(g.get('types', {}))}; "
          f"PR {g.get('pr_events')}, с размерами правки {g.get('pr_with_size_fields')}; коммитов в PushEvent {g.get('push_commits')}; "
          f"трейлеры ИИ {g.get('ai_trailers')}; событий ботов {g.get('bot_events')} из {g.get('events')}")
    w = res['wikimedia_recentchange']
    print(f"Wikimedia: событий {w.get('events')} за {w.get('seconds')} с ({w.get('per_second')}/с); ошибка {w.get('error')}")
    o = res['osm_minute']
    print(f"OSM: минута {o.get('sequence')} ({o.get('timestamp')}), правки {o.get('counts')}, ченджсетов {o.get('changesets')}")
    for s in res['sources']:
        print(f"{s['name']}: код {s.get('status')}, {s.get('seconds')} с; {s.get('summary') or s.get('headers') or s.get('error')}")
    print(f'всего {res["seconds"]} с')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
