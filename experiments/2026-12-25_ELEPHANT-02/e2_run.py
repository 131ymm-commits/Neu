#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELEPHANT-02: вызовы голов. Сам вызов, счётчик трат, повторы после сбоя, сторож лимита подписки — класс Calls из ELEPHANT-01 (elephant_run.py) без
изменений: каждая голова — отдельный процесс CLI без инструментов и настроек, из пустой папки вне репозитория. Правды здесь нет.

На задачу: одна голова со всей папкой (high) — 1 вызов; записки четырёх голов для каждого из двух разрезов (medium) — 8; председатель каждого
разреза (medium) — 4: дважды без фразы (none1, none2), с фразой whole и с фразой cut; прямой вопрос о разрезе (ask, medium) — 1 на разрез.
Записки разреза у всех пяти одни и те же.
Ключ: зерно|1|ветвь:усилие|роль. Готовые ключи не повторяются: продолжение с места — та же команда.

  python3 e2_run.py --out DIR --seeds 3001-3060 --limit USD [--workers 24] [--share 0.85] [--no-one] [--no-ask] [--stub ВИД]
  python3 e2_run.py borrow --archive calls.jsonl.gz --out DIR --seeds 2001-2020   — пилот: записки и ответ без фразы из ELEPHANT-01 (цена 0)
  python3 e2_run.py status DIR                                                    — сколько вызовов и чем кончились, без ответов"""
import argparse
import concurrent.futures as cf
import gzip
import json
import os
import sys
import threading
import time

import e2_prompts as Q
from e2_prompts import P, W
import elephant_run as R                                                 # путь к ELEPHANT-01 добавляет e2_prompts


R.P.formatted = Q.formatted                                               # только в этом процессе: файл ELEPHANT-01 не меняется


def keys(seed, one=True, ask=True):
    """Все ключи задачи."""
    out = [f'{seed}|{Q.FILL}|one:high|1'] if one else []
    for cut in Q.CUTS:
        out += [f'{seed}|{Q.FILL}|{cut}:{Q.EFFORT}|{r}' for r in [f'h{j}' for j in range(1, W.PARTS + 1)] + list(Q.ROLES) + ['ask'] * ask]
    return out


def run_task(c, pool, seed, one, ask):
    t, futs = Q.task(seed), []
    if one:
        futs.append(pool.submit(c.call, f'{seed}|{Q.FILL}|one:high|1', P.one(t), 'high'))
    heads = {cut: [pool.submit(c.call, f'{seed}|{Q.FILL}|{cut}:{Q.EFFORT}|h{j}', P.head(t, cut, j), Q.EFFORT) for j in range(1, W.PARTS + 1)]
             for cut in Q.CUTS}
    for cut, hs in heads.items():
        notes = [P.parse_note(h.result())[0] for h in hs]
        futs += [pool.submit(c.call, f'{seed}|{Q.FILL}|{cut}:{Q.EFFORT}|{role}', Q.chair(t, notes, say), Q.EFFORT) for role, say in Q.ROLES.items()]
        if ask:
            futs.append(pool.submit(c.call, f'{seed}|{Q.FILL}|{cut}:{Q.EFFORT}|ask', Q.ask(t, notes), Q.EFFORT))
    for f in futs:
        f.result()


def borrow(archive, out, seeds):
    """Строки ELEPHANT-01 для пилота: записки голов и ответ председателя без фразы (там его роль — chair, здесь none1). Цена 0: уже оплачены."""
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, 'calls.jsonl')
    assert not os.path.exists(path), 'папка пилота уже начата'
    want, n = {}, 0
    for s in seeds:
        for cut in Q.CUTS:
            pre = f'{s}|1|{cut}:{Q.EFFORT}|'
            want.update({pre + f'h{j}': pre + f'h{j}' for j in range(1, W.PARTS + 1)})
            want[pre + 'chair'] = pre + 'none1'
        want[f'{s}|1|one:high|1'] = f'{s}|1|one:high|1'
    with gzip.open(archive, 'rt', encoding='utf-8') as f, open(path, 'w', encoding='utf-8') as g:
        for x in f:
            r = json.loads(x)
            if r['key'] in want and r['status'] == 'ответ':
                g.write(json.dumps(dict(r, key=want.pop(r['key']), cost=0.0, source='ELEPHANT-01, 49b27d57'), ensure_ascii=False) + '\n')
                n += 1
    assert not want, f'нет в архиве: {list(want)[:3]}'
    print('взято из архива строк:', n)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ['status']:
        print(R.status(argv[1]))
        return 0
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', nargs='?', default='run', choices=['run', 'borrow'])
    ap.add_argument('--archive')
    ap.add_argument('--out', required=True)
    ap.add_argument('--seeds', required=True)
    ap.add_argument('--limit', type=float, default=0.0)
    ap.add_argument('--workers', type=int, default=24)
    ap.add_argument('--model', default='claude-haiku-5-5')
    ap.add_argument('--no-one', action='store_true')
    ap.add_argument('--no-ask', action='store_true')
    ap.add_argument('--stub')
    ap.add_argument('--share', type=float, help='предельная доля пятичасового лимита подписки')
    a = ap.parse_args(argv)
    seeds = W.parse_seeds(a.seeds)
    if a.cmd == 'borrow':
        borrow(a.archive, a.out, seeds)
        return 0
    stub = None
    if a.stub:
        import e2_stub
        stub = e2_stub.make(a.stub)
    os.environ.setdefault('ELEPHANT_HOME', '/home/user/neu_heads/elephant02')
    c = R.Calls(a.out, a.limit, a.model, a.workers, stub)
    print(f'задач: {len(seeds)} | готовых вызовов: {len(c.done)} | потрачено до старта: {c.spent:.4f} $ | предел: {a.limit} $ | CLI: {c.cli}', flush=True)
    t0, bad, end = time.time(), [], threading.Event()

    def watch():
        while True:
            u = R.usage(c.env, c.cwd, a.model)
            print(f'{time.time() - t0:7.0f} с | лимит подписки: {u} | вызовов {len(c.done)} | {c.spent:.4f} $', flush=True)
            c.guard(u, a.share)
            if end.wait(120):
                return
    if a.share and not stub:
        threading.Thread(target=watch, daemon=True).start()
    with cf.ThreadPoolExecutor(64) as pool, cf.ThreadPoolExecutor(max(2, a.workers // 2)) as outer:
        fs = {outer.submit(run_task, c, pool, s, not a.no_one, not a.no_ask): s for s in seeds}
        for n, f in enumerate(cf.as_completed(fs), 1):
            try:
                f.result()
            except R.Stop as e:
                bad.append((fs[f], str(e)))
            if n % 10 == 0 or n == len(fs):
                print(f'{time.time() - t0:7.0f} с | задач {n}/{len(fs)} | вызовов {len(c.done)} | {c.spent:.4f} $', flush=True)
    end.set()
    if bad:
        print('ОСТАНОВКА:', len(bad), 'задач не закончены; причина:', bad[0][1], flush=True)
    return 3 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
