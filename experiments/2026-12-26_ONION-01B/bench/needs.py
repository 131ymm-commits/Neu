"""ONION-01B, шаг 1: счёт перемен по меткам нужд (план, §3 и §4). Написан до того, как метки открыты. Модель не вызывается.
Объём перемены - добавленные непустые строки; доли нужд внутри перемены назвал читатель.
Запуск: python3 needs.py счёт ВЫХОД.json МЕТКИ INDEX.json [ГРУППЫ]     широкий край, согласие; с папкой групп - и строгий
        python3 needs.py списки ВЫХОД МЕТКИ INDEX.json [ПОДЛОЖЕННЫЕ.json]   списки для поиска одинаковых нужд
        python3 needs.py сверка ВЫХОД МЕТКИ INDEX.json ГРУППЫ ИСТОРИЯ   предложенные группы вместе с самими правками - проверяющему
        python3 needs.py строго ВЫХОД.json МЕТКИ INDEX.json LABELS   доля после сверки
        python3 needs.py образцы МЕТКИ INDEX.json      какие нужды пересказать для проверки чутья (по сиду)"""
import collections, glob, json, os, random, sys

import texts as T
from check_labels import code
from count import kappa, shared

SEED = 'ONION-01B/перемены'; CARE = set(T.JOBS['уход']); LISTS = [(r, g) for r in 'AB' for g in T.JOBS['кому нужно']]; short = lambda g: 'yaml' if g == 'yaml' else 'mixed'


def load(folder, reader): return {k: [{**x, 'code': code(x['code'])} for x in v] for f in sorted(glob.glob(f'{folder}/{reader}/*.json')) for k, v in json.load(open(f)).items()}


def spread(labels, index, group):
    """Объём набора по кодам: код -> программа -> строк."""
    by = collections.defaultdict(collections.Counter)
    for i, v in labels.items():
        g, p, _, _, plus, _ = index[i]
        for x in v if g == group else []: by[x['code']][p] += plus * float(x['share']) / sum(float(y['share']) for y in v)
    return by


def edge(labels, index, group):
    by = spread(labels, index, group); size = {c: sum(v.values()) for c, v in by.items()}; total = sum(size.values()); src = sum(len(T.filled(t.split('\n'))) for p in T.JOBS['кому нужно'][group]['программы'] for t in T.original(p).values())
    part = lambda codes: sum(size.get(c, 0) for c in codes); r = {'строк': total, 'размер исходников': src, 'в размерах': total / src, 'уход, доля': part(CARE) / total, 'без дела из списка, доля': size.get('other', 0) / total, 'по кодам': {c: {p: round(n, 1) for p, n in v.items()} for c, v in sorted(by.items(), key=lambda x: -size[x[0]])}}
    for kind in ('строго', 'щедро'): n = part(shared(group, kind)); r['широко, таблица ' + kind] = {'доля': n / total, 'в размерах': n / src, 'без args, доля': (n - size.get('args', 0)) / total, 'без args, в размерах': (n - size.get('args', 0)) / src}
    return r


main_code = lambda v: max(v, key=lambda x: float(x['share']))['code']
def agree(a, b, index, group): return kappa([(main_code(a[i]), main_code(b[i]), index[i][4]) for i in a if index[i][0] == group and index[i][4]])


def entries(labels, index, group):
    """Нужды набора без ухода за кодом: (номер нужды, программа, код, слова)."""
    return [(f'{i}.{k}', index[i][1], x['code'], ' '.join(str(x['need']).split())) for i, v in sorted(labels.items()) if index[i][0] == group for k, x in enumerate(v, 1) if x['code'] not in CARE]


def samples(labels, index):
    """По пять нужд каждого списка, которым нужен пересказ под видом другой программы; какой - решает сид."""
    out = []
    for r, g in LISTS:
        rng = random.Random(f'{SEED}/{r}/{short(g)}'); e = entries(labels[r], index, g); four = T.JOBS['кому нужно'][g]['программы']
        for i, p, c, n in rng.sample(e, 5): out.append({'список': f'{r}-{short(g)}', 'от': i, 'программа': p, 'под видом': rng.choice([q for q in four if q != p]), 'код': c, 'нужда': n, 'пересказ': ''})
    return out


def lists(out, labels, index, planted):
    """Список: номер | программа P1-P4 | дело | нужда; порядок внутри дела случайный. Ключ к номерам - отдельно, искателю он не показывается. Пять чужих нужд - из другого набора того же читателя, из дел, которых у этого набора нет."""
    key = {}
    for r, g in LISTS:
        name = f'{r}-{short(g)}'; rng = random.Random(f'{SEED}/список/{name}'); four = T.JOBS['кому нужно'][g]['программы']; alias = {p: f'P{i}' for i, p in enumerate(rng.sample(four, 4), 1)}; other = next(x for x in T.JOBS['кому нужно'] if x != g)
        rows = [(i, p, c, n) for i, p, c, n in entries(labels[r], index, g)] + [('пересказ ' + x['от'], x['под видом'], x['код'], x['пересказ']) for x in planted if x['список'] == name]; mine = set(T.JOBS['кому нужно'][g]['строго']) | {'other'}
        alien = [e for e in entries(labels[r], index, other) if e[2] not in mine]; rows += [('чужая ' + i, rng.choice(four), c, n) for i, p, c, n in rng.sample(alien, min(5, len(alien)))]
        rng.shuffle(rows); rows.sort(key=lambda x: x[2]); key[name] = {f'N{k:03d}': [i, p, c] for k, (i, p, c, n) in enumerate(rows, 1)}
        open(f'{out}/{name}.txt', 'w').write('\n'.join(f'N{k:03d} | {alias[p]} | {c} | {n}' for k, (i, p, c, n) in enumerate(rows, 1)) + '\n'); print(name, 'нужд', len(rows))
    json.dump(key, open(f'{out}/key.json', 'w'), ensure_ascii=False, indent=0)


def verify(out, labels, index, folder, hist):
    """Списки для проверяющего: группы искателя и шесть обманок (две нужды одного дела из разных программ, которые искатель вместе не поставил), вперемешку; следом - сами правки.
    Пересказы убраны: правок у них нет. Чужие нужды остаются со своими правками. Ключ - отдельно: что в списке обманка."""
    key = json.load(open(folder + '/key.json')); real = {}; diff = {x['id']: T.show(x) for v in T.changes(hist).values() for x in v}
    for r, g in LISTS:
        name = f'{r}-{short(g)}'; k = key[name]; rng = random.Random(f'{SEED}/сверка/{name}'); line = {x.split(' | ')[0]: x.split(' | ', 3) for x in open(f'{folder}/{name}.txt').read().splitlines()}; true = lambda n: not k[n][0].startswith('пересказ'); prog = lambda n: line[n][1]
        rows = [(x['need'], [n for n in x['members'] if true(n)]) for x in json.load(open(f'{folder}/{name}.json'))]; rows = [(w, m) for w, m in rows if len({prog(n) for n in m}) >= 2]; near = {frozenset((a, b)) for _, m in rows for a in m for b in m}
        pairs = [(a, b) for a in line for b in line if a < b and true(a) and true(b) and not k[a][0].startswith('чужая') and not k[b][0].startswith('чужая') and line[a][2] == line[b][2] and prog(a) != prog(b) and frozenset((a, b)) not in near]
        both = [('группа', w, m) for w, m in rows] + [('обманка', line[a][3], [a, b]) for a, b in rng.sample(pairs, 6)]; rng.shuffle(both); ch = lambda n: k[n][0].replace('чужая ', '').split('.')[0]; real[name] = {f'G{i:02d}': [kind, m] for i, (kind, _, m) in enumerate(both, 1)}
        text = '\n\n'.join(f'G{i:02d} | {w}\n' + '\n'.join(f'  {n} | {prog(n)} | {ch(n)} | {line[n][3]}' for n in m) for i, (_, w, m) in enumerate(both, 1)); used = sorted({ch(n) for _, _, m in both for n in m})
        open(f'{out}/{name}.txt', 'w').write('GROUPS\n\n' + text + '\n\nCHANGES\n\n' + '\n\n'.join(diff[c] for c in used) + '\n'); print(name, 'групп', len(rows), 'обманок 6, перемен', len(used), 'знаков', os.path.getsize(f'{out}/{name}.txt'))
    json.dump(real, open(f'{out}/key.json', 'w'), ensure_ascii=False, indent=0)


def strict(groups, key, labels, index, group):
    """groups: проверенные группы списка [[номера]]. Объём - все копии нужды; группа считается, если в ней хотя бы две программы набора."""
    src = sum(len(T.filled(t.split('\n'))) for p in T.JOBS['кому нужно'][group]['программы'] for t in T.original(p).values()); total = sum(index[i][4] for i in labels if index[i][0] == group); took = {}
    for g in groups:
        real = [key[n][0] for n in g if not key[n][0].startswith(('пересказ', 'чужая'))]
        if len({index[x.split('.')[0]][1] for x in real}) >= 2: took |= {x: None for x in real}
    n = 0
    for x in took: i, k = x.split('.'); v = labels[i]; n += index[i][4] * float(v[int(k) - 1]['share']) / sum(float(y['share']) for y in v)
    return {'нужд': len(took), 'строк': n, 'доля': n / total, 'в размерах': n / src}


def nose(groups, key):
    """Чутьё поиска: сколько пересказов оказалось в одной группе со своей нуждой и сколько чужих нужд попало в группы."""
    where = collections.defaultdict(set)
    for k, g in enumerate(groups):
        for n in g: where[key[n][0]].add(k)
    twins = [v[0] for v in key.values() if v[0].startswith('пересказ')]; alien = [v[0] for v in key.values() if v[0].startswith('чужая')]; return {'пересказов': len(twins), 'найдено': sum(bool(where[t] & where[t.split(' ')[1]]) for t in twins), 'чужих': len(alien), 'чужих в группах': sum(bool(where[t]) for t in alien)}


def verdicts(name, group, reader, labels, index, folder):
    """Приговоры проверяющего по одному списку: строгая доля (низ - только holds, верх - вместе с unsure), сколько обманок и чужих нужд он пропустил."""
    key = json.load(open(folder + '/groups/key.json'))[name]; real = json.load(open(folder + '/verify/key.json'))[name]; said = json.load(open(f'{folder}/verify/{name}.json')); assert set(said) == set(real), set(real) ^ set(said)
    for q, v in said.items(): assert set(v['holds']) | set(v['unsure']) <= set(real[q][1]), q
    own = lambda n: key[n][0].replace('чужая ', '').split('.')[0]; two = lambda m: len({index[own(n)][1] for n in m}) >= 2; prop = {q: v for q, v in real.items() if v[0] == 'группа'}; dec = {q: v for q, v in real.items() if v[0] == 'обманка'}
    low = [said[q]['holds'] for q in prop]; high = [said[q]['holds'] + said[q]['unsure'] for q in prop]; al = [n for _, m in prop.values() for n in m if key[n][0].startswith('чужая')]
    return {'групп': len(prop), 'устояло групп': sum(map(two, low)), 'низ': strict(low, key, labels[reader], index, group), 'верх': strict(high, key, labels[reader], index, group), 'обманок': len(dec), 'обманок устояло': sum(two(said[q]['holds']) for q in dec),
            'чужих нужд в группах': len(al), 'чужих устояло': sum(n in said[q]['holds'] for q, (_, m) in prop.items() for n in m if key[n][0].startswith('чужая') and two(said[q]['holds']))}


def main():
    what, *a = sys.argv[1:]; folder, idx = (a[0], a[1]) if what == 'образцы' else (a[1], a[2]); index = json.load(open(idx)); labels = {r: load(folder, r) for r in 'AB'}; assert set(labels['A']) == set(labels['B']) == set(index)
    if what == 'образцы': return print(json.dumps(samples(labels, index), ensure_ascii=False, indent=1))
    if what == 'сверка': os.makedirs(a[0], exist_ok=True); return verify(a[0], labels, index, a[3], a[4])
    if what == 'строго':
        out = {}
        for r, g in LISTS:
            n = f'{r}-{short(g)}'; v = out[n] = verdicts(n, g, r, labels, index, a[3]); print(n, 'групп', v['групп'], 'устояло', v['устояло групп'], '| доля', *[f'{100 * v[k]["доля"]:.1f} = {v[k]["в размерах"]:.2f} размера' for k in ('низ', 'верх')], '| обманок', v['обманок устояло'], 'из', v['обманок'], '| чужих', v['чужих устояло'], 'из', v['чужих нужд в группах'])
        json.dump(out, open(a[0], 'w'), ensure_ascii=False, indent=1); return
    if what == 'списки': os.makedirs(a[0], exist_ok=True); return lists(a[0], labels, index, json.load(open(a[3])) if len(a) > 3 else [])
    res = {g: {'читатели между собой': agree(labels['A'], labels['B'], index, g), **{r: edge(labels[r], index, g) for r in 'AB'}} for g in T.JOBS['кому нужно']}; pc = lambda x: f'{100 * x:.1f}'
    for g, v in res.items():
        for r in 'AB': x = v[r]; print(g, r, 'строк', x['строк'], f'= {x["в размерах"]:.2f} размера | уход', pc(x['уход, доля']), '| широко', *[f'{pc(x["широко, таблица " + k]["доля"])} = {x["широко, таблица " + k]["в размерах"]:.2f} размера (без args {x["широко, таблица " + k]["без args, в размерах"]:.2f})' for k in ('строго', 'щедро')])
        print(g, 'каппа', round(v['читатели между собой']['каппа'], 2), 'согласие', pc(v['читатели между собой']['согласие']))
    json.dump(res, open(a[0], 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__': main()
