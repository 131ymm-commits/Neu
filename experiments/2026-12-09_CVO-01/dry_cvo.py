#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CVO-01 (ред. 2): сухой прогон всей цепочки на заглушке API, без ключа и без трат, — для раннера (gha_par/cvo01_dry.sh).
В OUT пишутся только сводки без правды: время и отбросы генератора, проверки цепочки, счёт заглушки. Задачи (с правдой)
и ответы заглушки лежат во временной папке TMP и в репозиторий не попадают.
Зёрна сухого прогона — 800000–800009: не проверки кода (11–14), не пилот (900000+), не тест (100000+).
  python3 dry_cvo.py OUT TMP"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
sys.path.insert(0, HERE)
import cvo  # noqa: E402

TEMPLATES = ('T2', 'T3', 'T4', 'T5', 'T6')
SEEDS = range(800000, 800010)
CAP1, CAP2 = 0.30, 5.0          # долларов заглушки: первый запуск должен упереться в предел, второй — дойти до конца


def main(out, tmp):
    checks = {}
    t0 = time.time()
    items, per = [], []
    for T in TEMPLATES:
        for s in SEEDS:
            t1 = time.time()
            it = cvo.make_item(T, s)
            items.append(it)
            per.append(dict(id=it['id'], seconds=round(time.time() - t1, 3), attempts=it['gen']['attempts'], rejects=it['gen']['rejects'],
                            n_examples=it['gen']['n_examples'], n_struct_ok=it['gen']['n_struct_ok'],
                            n_queries=len(it['public']['queries']), n_far=int(sum(it['secret']['far']))))
    gen_s = round(time.time() - t0, 2)
    items_path = os.path.join(tmp, 'items_dry.json')
    json.dump(dict(items=items, n0=20), open(items_path, 'w', encoding='utf-8'), ensure_ascii=False)
    checks['генерация: у каждой задачи 8 точек запроса, из них 5 далёких'] = all(p['n_queries'] == 8 and p['n_far'] == 5 for p in per)

    ans = os.path.join(tmp, 'answers_dry.json')
    base = ['run', '--items', items_path, '--arms', 'S1,SK,C,A', '--k', '12', '--stub', '--out', ans, '--workers', '4']
    cvo.main(base + ['--cap-usd', str(CAP1)])
    d1 = json.load(open(ans, encoding='utf-8'))
    cvo.main(base + ['--cap-usd', str(CAP2)])
    d2 = json.load(open(ans, encoding='utf-8'))
    ids = [r['id'] for r in d2['answers']]
    per_item = [cvo.item_cost(r) for r in d2['answers']]
    overshoot = d1['spent_usd'] - CAP1
    checks['первый запуск остановлен пределом, сделанное сохранено'] = (bool(d1['error']) and d1['error'].startswith('предел трат')
                                                                       and 0 < len(d1['answers']) < len(items))
    checks['превышение предела в первом запуске — не больше 16 вызовов в полёте'] = overshoot <= 16 * max(
        r.get('cost', 0.0) for x in d2['answers'] for r in x.get('SK', [])) + 1e-12
    checks['продолжение: все задачи ровно по разу'] = sorted(ids) == sorted(it['id'] for it in items) and len(set(ids)) == len(ids)
    checks['продолжение: ошибки нет, траты не больше предела'] = d2['error'] is None and d2['spent_usd'] <= CAP2
    checks['счётчик вызовов сходится с записями ответов'] = d2['calls'] >= sum(
        1 + 1 + len(r['SK']) + 14 for r in d2['answers'])          # S1, A, K проходов, совет не меньше 14 вызовов

    sc = os.path.join(out, 'score_stub.json')
    cvo.main(['score', '--items', items_path, '--answers', ans, '--best-head', 'Скептик', '--out', sc])
    s = json.load(open(sc, encoding='utf-8'))
    checks['счёт заглушки идёт до конца: ветви и парные сравнения'] = ({'S1', 'S4', 'SK', 'R', 'R2', 'C', 'B1', 'A'} <= set(s['summary'])
                                                                      and s['paired']['C-SK']['n'] == len(items))

    r = subprocess.run([sys.executable, os.path.join(ROOT, 'tools', 'raw_status.py'), ans], capture_output=True, text=True)
    open(os.path.join(out, 'raw_status.txt'), 'w', encoding='utf-8').write(r.stdout + r.stderr)
    checks['raw_status читает вывод прогона, код 0'] = r.returncode == 0 and 'answers_dry.json' in r.stdout

    summary = dict(gen=dict(n=len(items), seconds=gen_s, max_item_seconds=max(p['seconds'] for p in per), per_item=per),
                   run=dict(first=dict(items=len(d1['answers']), spent_usd=d1['spent_usd'], calls=d1['calls'], error=d1['error']),
                            final=dict(items=len(d2['answers']), spent_usd=d2['spent_usd'], calls=d2['calls'], error=d2['error'],
                                       stub_cost_per_item_mean=sum(per_item) / len(per_item), seconds=d2['seconds'])),
                   checks=checks, failed=[k for k, v in checks.items() if not v])
    json.dump(summary, open(os.path.join(out, 'dry_summary.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for k, v in checks.items():
        print(('✓ ' if v else '✗ ') + k)
    print(f'генерация: {len(items)} задач за {gen_s} с (самая долгая {summary["gen"]["max_item_seconds"]} с)')
    print(f'провалов: {len(summary["failed"])}')
    return 1 if summary['failed'] else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1], sys.argv[2]))
