"""ONION-01B, шаг 2: что заметит сравнение тел. Опора - три тела пилота (Haiku, YAML): главная мера по меткам шага 1. Оценка Монте-Карло; нормальный разброс - допущение, разброс по трём телам известен плохо, поэтому берутся три значения.
Запуск на раннере: python3 power.py ВЫХОД.json НАБЛЮДЕНИЯ.json.xz [--n 40000]. НАБЛЮДЕНИЯ - trace.json.xz шага 1 или файл branch_measure.py с ключом --pilot."""
import argparse, collections, json, math, os, random, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import branch_measure as M, texts as T      # noqa: E402

EFFECTS = (0, 4, 6, 8, 10, 12, 15)


def base(seen):
    tr = M.unpack(seen); tr = tr.get('тела', tr); out = {}
    for n, (_, _, files) in M.pilot().items(): out[n] = M.body(files, tr.get(n) or tr['claude-haiku-5-5 ' + n[6:]], [json.load(open(f'{T.HOME}/labels/functions/{q}/{n}.json')) for q in 'AB'])
    return out


def chance(k1, k2, sd, effect, n, rng):
    """Как часто правило чтения скажет каждое из своих слов, если вторая группа на самом деле выше на effect пунктов."""
    c = collections.Counter()
    for _ in range(n): g = M.gap({i: rng.gauss(0, sd) for i in range(k1)}, {i: rng.gauss(effect, sd) for i in range(k2)}, False); c['выше нуля'] += g['от'] > 0; c[M.reading(g)] += 1
    return {k: round(v / n, 4) for k, v in c.items()}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('seen'); ap.add_argument('--n', type=int, default=40_000); a = ap.parse_args(); b = base(a.seen); v = [100 * x['главная'] for x in b.values()]; f = [100 * x['главная, по функциям'] for x in b.values()]; top = [[100 * q['если слить'] for q in x['читатели']] for x in b.values()]
    res = {'пилот': {n: {k: x[k] for k in ('главная', 'главная, по функциям', 'мера 1', 'строк без ключей', 'строк в функциях', 'читатели', 'верно')} for n, x in b.items()}, 'главная': {'среднее': st.mean(v), 'разброс': st.stdev(v)}, 'по функциям': {'среднее': st.mean(f), 'разброс': st.stdev(f)}, 'если слить': [st.mean(x[i] for x in top) for i in (0, 1)], 'испытаний': a.n, 'мощность': {}}
    for k1, k2 in ((3, 3), (3, 5), (5, 5)):
        for sd in (round(st.stdev(v), 2), 3.5, 5.0):
            for e in EFFECTS: res['мощность'][f'{k1} и {k2} тел, разброс {sd}, прирост {e}'] = chance(k1, k2, sd, e, a.n, random.Random(f'ONION-01B/мощность/{k1}/{k2}/{sd}/{e}'))
    json.dump(res, open(a.out, 'w'), ensure_ascii=False, indent=1); print({k: res[k] for k in ('главная', 'по функциям', 'если слить')})
    for k, x in res['мощность'].items(): print(k, x)


if __name__ == '__main__': main()
