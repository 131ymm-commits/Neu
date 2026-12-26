"""ONION-01B, шаг 1, после независимой проверки (†): сколько строк сберегла бы одна правка вместо нескольких и сколько надо сберечь, чтобы вернуть цену переваривания. Пишет labels/saving.json.
Порог пилота «от 0,5 до 1,4 размера» - это объём общих перемен при чужом допущении, что общая библиотека сберегает 59 % их строк (make_report.py пилота, SAVED). Здесь сбережение считается по самим группам:
правка делается один раз, в самой длинной из программ группы, остальные копии не нужны. Два края. Низ: группы, которые проверяющий принял, нужда отдана одной группе. Верх: вместе со спорными, группы с общей нуждой склеены - так сбережение больше.
Запуск: python3 saving.py"""
import collections, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '../../2026-12-25_ONION-01/bench')]
import make_report as M, strict_read as R      # noqa: E402  (порог пилота; метки, ключи, доли нужд)


def needs(name, unsure=False):
    """Группы списка: [{нужда: строк}], только свои нужды; группа держится, если программ в ней не меньше двух."""
    r = name[0]; out = []
    for q, v in R.load(f'verify/{name}.json').items():
        if R.real[name][q][0] != 'группа': continue
        own = {R.key[name][n][0] for n in v['holds'] + (v['unsure'] if unsure else []) if not R.key[name][n][0].startswith('чужая')}
        if len({R.ix[x.split('.')[0]][1] for x in own}) >= 2: out.append({x: R.ix[x.split('.')[0]][4] * R.part(r, x) for x in own})
    return out


def apart(groups):
    """Каждая нужда - в одной группе, самой большой."""
    took, out = set(), []
    for g in sorted(groups, key=lambda g: -sum(g.values())): out.append({x: n for x, n in g.items() if x not in took}); took |= set(g)
    return out


def glued(groups):
    """Группы с общей нуждой склеены в одну."""
    out = []
    for g in groups:
        meet = [h for h in out if set(h) & set(g)]; out = [h for h in out if not set(h) & set(g)] + [{x: n for h in [*meet, g] for x, n in h.items()}]
    return out


def spared(groups, who=lambda x: R.ix[x.split('.')[0]][1]):
    """Сбережено: все копии минус программа, у которой их больше."""
    n = 0.0
    for g in groups:
        by = collections.Counter()
        for x, k in g.items(): by[who(x)] += k
        n += sum(by.values()) - max(by.values(), default=0)
    return n


def edges():
    """Порог пилота по наборам, двумя способами (цена строки - по стыку и по программе с нуля), в размерах исходных программ: объём общих перемен и сбережённые строки."""
    h = json.load(open(os.path.join(M.G, 'onion01_an/pilot.json')))['модели'][M.HAIKU]; out = {}; o = M.own()
    for g, _, _ in R.SETS:
        c = h['переваривание']['цепочки'][g + '-1']; q = [r for k, r in o.items() if r['фаза'] == 'scratch' and k.startswith(M.HAIKU) and r['программа'] in c['порядок']]; assert len(q) == 4
        v = sorted([M.changes(h, g), M.mean3(h, g) / (sum(r['цена'] for r in q) / sum(r['своих строк'] for r in q) * M.SAVED) / c['строк исходников']]); out[g] = {'объём': v, 'сбережено': [x * M.SAVED for x in v]}
    assert abs(min(x for v in out.values() for x in v['объём']) - M.edges(h)[0]) < 1e-9 and abs(max(x for v in out.values() for x in v['объём']) - M.edges(h)[1]) < 1e-9, 'порог не тот, что в отчёте пилота'; return out


def main():
    need = edges(); out = {}
    for g, s, size in R.SETS:
        w = out[g] = {'нужно': need[g]}
        for r in 'AB':
            low, high = needs(f'{r}-{s}'), needs(f'{r}-{s}', True); vol = lambda v: sum({x: n for q in v for x, n in q.items()}.values())
            w[r] = {'объём': vol(low) / size, 'объём со спорными': vol(high) / size, 'сбережено, низ': spared(apart(low)) / size, 'сбережено, верх': spared(glued(high)) / size, 'доля объёма': [spared(apart(low)) / vol(low), spared(glued(high)) / vol(high)]}
        a, b = (set(R.volumes(r, s)) for r in 'AB'); w['спорят читатели, перемен'] = len(a ^ b); print(g, json.dumps(w, ensure_ascii=False))
    names = [f'{r}-{s}' for r in 'AB' for _, s, _ in R.SETS]; doubt = {R.key[m][n][0].split('.')[0] for m in names for q, v in R.load(f'verify/{m}.json').items() if R.real[m][q][0] == 'группа' for n in v['unsure'] if not R.key[m][n][0].startswith('чужая')}
    out['спорных'] = len(doubt); out['спорных прочитано'] = len(doubt & {i for v in R.load('verify/by-hand.json')['вердикты'].values() for i in v}); print('спорных', out['спорных'], 'прочитано', out['спорных прочитано']); json.dump(out, open(R.L + 'saving.json', 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    who = lambda x: x[0]; g = [{'a1': 10, 'b1': 4}, {'b1': 4, 'c1': 3}, {'d1': 5, 'e1': 5}]     # своя проверка на примере, посчитанном руками
    assert spared(apart(g), who) == 4 + 0 + 5 and spared(glued(g), who) == 7 + 5, (spared(apart(g), who), spared(glued(g), who)); main()
