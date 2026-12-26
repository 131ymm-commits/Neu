"""ONION-01B, шаг 2: что заметят два сравнения тел. Опора - три тела пилота (Haiku, YAML) с метками шага 1. Оценка Монте-Карло; нормальный разброс - допущение, разброс по трём телам известен плохо, поэтому берутся три значения.
Просьба: три тела пилота против трёх или пяти тел «точно», главная мера. Свобода: три против трёх или пять против пяти, мера «дела YAML».
Оговорка про все строки с разбором ключей (branch_measure.checked) в расчёт не входит: с ней прирост от просьбы будет замечен не чаще, чем здесь.
Запуск на раннере: python3 power.py ВЫХОД.json НАБЛЮДЕНИЯ.json.xz [--n 40000]. НАБЛЮДЕНИЯ - trace.json.xz шага 1 или файл branch_measure.py с ключом --pilot."""
import argparse, collections, json, os, random, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import branch_measure as M, texts as T      # noqa: E402

CASES = {'просьба': {'мера': 'главная', 'пары': ((3, 3), (3, 5)), 'приросты': (0, 4, 6, 8, 12, 15), 'разбросы': (3.5, 5.0)}, 'свобода': {'мера': 'дела YAML', 'пары': ((3, 3), (5, 5)), 'приросты': (0, 15, 30, 45, 60), 'разбросы': (20.0, 30.0)}}


def base(seen):
    tr = M.unpack(seen); tr = tr.get('тела', tr); out = {}
    for n, (_, _, files) in M.pilot().items(): out[n] = M.body(files, tr.get(n) or tr['claude-haiku-5-5 ' + n[6:]], [json.load(open(f'{T.HOME}/labels/functions/{q}/{n}.json')) for q in 'AB'])
    return out


def chance(k1, k2, sd, effect, big, n, rng):
    """Как часто правило чтения скажет каждое из своих слов, если вторая группа на самом деле выше на effect пунктов."""
    c = collections.Counter()
    for _ in range(n): g = M.gap({i: rng.gauss(0, sd) for i in range(k1)}, {i: rng.gauss(effect, sd) for i in range(k2)}, False); c['выше нуля'] += g['от'] > 0; c[M.reading(g, big)] += 1
    return {k: round(v / n, 4) for k, v in c.items()}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('out'); ap.add_argument('seen'); ap.add_argument('--n', type=int, default=40_000); a = ap.parse_args(); b = base(a.seen); top = lambda k: [st.mean(100 * x['читатели'][i][k] for x in b.values()) for i in (0, 1)]; gain = [100 * (q['главная, если слить чтение и запись YAML'] - x['главная']) for x in b.values() for q in x['читатели']]; keep = ('главная', 'главная, по функциям', 'всё тело, по строкам', 'дела YAML', 'дела YAML, по читателям', 'дела YAML, исполнимых строк', 'программ у самой общей функции', 'мера 1', 'строк без ключей', 'строк в функциях', 'читатели', 'верно')
    res = {'пилот': {n: {k: x[k] for k in keep} for n, x in b.items()}, 'меры': {k: (lambda v: {'среднее': st.mean(v), 'разброс': st.stdev(v)})([100 * x[k] for x in b.values()]) for k in ('главная', 'главная, по функциям', 'всё тело, по строкам', 'дела YAML')}, 'главная, если слить все общие дела': top('главная, если слить все общие дела'), 'слить только YAML: прирост главной': {'от': min(gain), 'до': max(gain), 'среднее': st.mean(gain)}, 'испытаний': a.n, 'пороги': M.BIG, 'мощность': {}}
    for what, c in CASES.items():
        for k1, k2 in c['пары']:
            for sd in (round(res['меры'][c['мера']]['разброс'], 2), *c['разбросы']):
                for e in c['приросты']: res['мощность'].setdefault(what, []).append({'тел': [k1, k2], 'разброс': sd, 'прирост': e, 'слова': chance(k1, k2, sd, e, M.BIG[what], a.n, random.Random(f'ONION-01B/мощность/{what}/{k1}/{k2}/{sd}/{e}'))})
    json.dump(res, open(a.out, 'w'), ensure_ascii=False, indent=1); print(res['меры'], res['главная, если слить все общие дела'], res['слить только YAML: прирост главной'])
    for what, v in res['мощность'].items():
        for x in v: print(what, x['тел'], 'разброс', x['разброс'], 'прирост', x['прирост'], x['слова'])


if __name__ == '__main__': main()
