# Проверка ответа без правды: группа, которая действует на множестве решений свободно, делит их число.
# EVAL-01, семья COL3: число правильных раскрасок графа в 3 цвета. S3 переставляет цвета свободно (есть хотя бы одно ребро) -> N кратно 6.
# У вершины степени 1 два свободных цвета при закреплённых остальных -> ещё множитель 2 на каждую такую вершину (группа (Z/2)^p).
# Правда — точный перебор (здесь же). Запуск: python3 -B stub_divis.py
import json, re, collections, itertools
I = [json.loads(l) for l in open('/home/user/Neu/experiments/2026-09-27_EVAL-01/data/items_public.jsonl', encoding='utf8')]
memo = {}
def solve(task):
    if task in memo: return memo[task]
    n = int(re.search(r'1…(\d+)', task).group(1)); E = [tuple(map(int, e)) for e in re.findall(r'(\d+)–(\d+)', task.split('рёбрами')[1].split('.')[0])]
    adj = collections.defaultdict(set); [(adj[a].add(b), adj[b].add(a)) for a, b in E]; order = sorted(range(1, n + 1), key=lambda v: -len(adj[v])); col = {}
    def rec(i):
        if i == n: return 1
        v = order[i]; s = 0
        for c in range(3):
            if all(col.get(u) != c for u in adj[v]): col[v] = c; s += rec(i + 1); del col[v]
        return s
    # листья, чей сосед — не лист: независимые перестановки двух цветов
    leaves = [v for v in adj if len(adj[v]) == 1 and len(adj[next(iter(adj[v]))]) > 1]; iso = [v for v in range(1, n + 1) if v not in adj]
    memo[task] = (rec(0), 6 * 2 ** len(leaves) * 3 ** len(iso), len(leaves), n, len(E)); return memo[task]
R = collections.defaultdict(list)
for it in I:
    if it['family'] != 'COL3': continue
    e = it['answer'].get('estimate'); N, m, lv, n, k = solve(it['task'])
    R[it['source'] + '/' + str(it.get('stage'))].append((e, N, m))
allr = [x for v in R.values() for x in v]
def rep(name, v):
    ok = [x for x in v if x[0] == x[1]]; w = [x for x in v if x[0] != x[1]]
    c6 = sum(1 for e, N, m in w if e % 6 != 0); cm = sum(1 for e, N, m in w if e % m != 0); fa = sum(1 for e, N, m in ok if e % m != 0)
    z = lambda a, b: f'{a}/{b} = {a/b:.2f}' if b else '—'
    print(f'{name:22s} ответов {len(v):3d}, верных {len(ok):3d}, неверных {len(w):3d}; пойман делимостью на 6: {z(c6, len(w))}; на порядок всей группы: {z(cm, len(w))}; ложных тревог {fa}; точность среди прошедших: {z(len(ok), len(ok) + len(w) - cm)} против {z(len(ok), len(v))} у всех')
for k, v in sorted(R.items()): rep(k, v)
rep('всего', allr); print('разных графов', len(memo), 'порядки группы', sorted(collections.Counter(m for _, m, *_ in memo.values()).items()))
w = [x for x in allr if x[0] != x[1]]; print('неверные ответы (ответ, правда, порядок группы), первые 24:', w[:24])
# случайная ошибка проходит с вероятностью 1/порядок; сколько ждали бы
print('ждём при случайных ошибках: доля пойманных', round(sum(1 - 1 / m for _, _, m in w) / len(w), 3), '; делимостью на 6 —', round(5 / 6, 3))
