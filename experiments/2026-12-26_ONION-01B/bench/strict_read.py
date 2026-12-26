"""ONION-01B: чтение решений проверяющих (после данных). Крупные принятые перемены (от 15 строк) прочитаны подряд, не вслепую; по остальным - слепая выборка 12 принятых и 12 отклонённых.
Запуск: python3 strict_read.py крупные НАБОР ОТ ДО | счёт | выборка. Вердикты - labels/verify/by-hand.json и blind-sample.json; слепые доли независимого проверяющего - check-blind.json.
Порядок чтения: сначала 36 крупных перемен (SEEN) подряд, потом слепая выборка из остальных, потом остальные крупные; «выборка» собирает её заново по сиду и сверяет с записанной."""
import collections, json, os, random, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import needs as N, texts as T     # noqa: E402
L = os.path.dirname(HERE) + '/labels/'; HIST = os.path.join(HERE, '../../../gha_out/onion01b_hist/hist')
SETS = (('yaml', 'yaml', 3764), ('разные', 'mixed', 1343)); FROM = 15       # набор, имя в файлах, строк у исходных программ
SEEN = set('C039 C043 C098 C275 C301 C134 C400 C009 C370 C170 C128 C272 C044 C322 C091 C369 C019 C015 C309 C271 C006 C380 C215 C273 C145 C176 C102 C099 C052 C058 C241 C069 C117 C031 C021 C080'.split())      # прочитаны до выборки
load = lambda f: json.load(open(L + f))
ix, key, real = load('changes-index.json'), load('groups/key.json'), load('verify/key.json'); lab = {r: N.load(L + 'needs', r) for r in 'AB'}


def part(r, x): i, k = x.split('.'); v = lab[r][i]; return float(v[int(k) - 1]['share']) / sum(float(y['share']) for y in v)


def chain(name):
    """Принятые нужды по переменам: {перемена: {(нужда, группа)}}. Группа засчитана, если в ней остались нужды двух программ."""
    got = collections.defaultdict(set)
    for q, v in load(f'verify/{name}.json').items():
        own = [key[name][n][0] for n in v['holds'] if not key[name][n][0].startswith('чужая')] if real[name][q][0] == 'группа' else []
        if len({ix[x.split('.')[0]][1] for x in own}) >= 2:
            for x in own: got[x.split('.')[0]].add((x, q))
    return got


def volumes(r, s): return {i: ix[i][4] * sum(part(r, x) for x in {x for x, _ in v}) for i, v in chain(f'{r}-{s}').items()}


def sample():
    """Слепая выборка: из каждого списка по три принятые и три отклонённые нужды из непрочитанных перемен."""
    rng = random.Random('ONION-01B/сверка'); items = []
    for name in ('A-yaml', 'B-yaml', 'A-mixed', 'B-mixed'):
        said = load(f'verify/{name}.json'); yes, no = [], []
        for q, v in said.items():
            for n in real[name][q][1] if real[name][q][0] == 'группа' else []:
                x = key[name][n][0]
                if x.startswith('чужая') or x.split('.')[0] in SEEN: continue
                if n in v['holds']: yes.append((name, q, n))
                elif n not in v['unsure']: no.append((name, q, n))
        items += rng.sample(yes, 3) + rng.sample(no, 3)
    rng.shuffle(items); return items


def score(vol, verdict, yes, soft):
    big = {i: v for i, v in vol.items() if i in verdict}; rest = sum(v for i, v in vol.items() if i not in verdict); sure = sum(v * verdict[i][0] for i, v in big.items())
    return {'принято': sum(vol.values()), 'прочитано': sum(big.values()), 'подтверждено': sure, 'остаток': rest, 'низ': sure + rest * yes, 'верх': sure + rest * soft, 'крупные без вердикта': sorted(i for i, v in vol.items() if v >= FROM and i not in verdict)}


def main():
    b = [x for x in load('verify/blind-sample.json')]; ok = [x for x in b if x['проверяющий'] == 'да']; yes, soft = (sum(x['я'] in w for x in ok) / len(ok) for w in (('да',), ('да', 'сомнение'))); V = load('verify/by-hand.json')['вердикты']; res = {}; second = {k: v[1] for k, v in load('verify/check-blind.json').items() if k[0] == 'C'}
    print('слепая выборка: из', len(ok), 'принятых подтверждаю', sum(x['я'] == 'да' for x in ok), 'сомневаюсь', sum(x['я'] == 'сомнение' for x in ok), '| из', len(b) - len(ok), 'отклонённых принял бы', sum(x['я'] == 'да' for x in b if x['проверяющий'] == 'нет'), 'сомневаюсь', sum(x['я'] == 'сомнение' for x in b if x['проверяющий'] == 'нет'))
    for g, s, size in SETS:
        tot = sum(v[4] for v in ix.values() if v[0] == g); vol = {r: volumes(r, s) for r in 'AB'}; both = set(vol['A']) & set(vol['B'])
        res[g] = {'строк перемен': tot, 'размер исходных': size, 'перемен принято': [len(vol['A']), len(vol['B']), len(both)], 'обе цепочки': sum(min(vol['A'][i], vol['B'][i]) for i in both), 'хотя бы одна': sum(max(vol['A'].get(i, 0), vol['B'].get(i, 0)) for i in set(vol['A']) | set(vol['B']))}
        for r in 'AB': res[g][r] = score(vol[r], V[s], yes, soft); res[g][r]['с долями проверяющего'] = {k: score(vol[r], {i: [second.get(i, v[0])] for i, v in V[s].items()}, yes, soft)[k] for k in ('низ', 'верх')}
        w = res[g]; print(f'{g}: принято обеими {100 * w["обе цепочки"] / tot:.1f} % = {w["обе цепочки"] / size:.2f} размера, хотя бы одной {100 * w["хотя бы одна"] / tot:.1f} % = {w["хотя бы одна"] / size:.2f}')
        for r in 'AB': x = w[r]; print(f'  цепочка {r}: проверяющий принял {100 * x["принято"] / tot:.1f} % = {x["принято"] / size:.2f} размера; моё чтение {100 * x["низ"] / tot:.1f}-{100 * x["верх"] / tot:.1f} % = {x["низ"] / size:.2f}-{x["верх"] / size:.2f}; прочитано {100 * x["прочитано"] / x["принято"]:.0f} % принятого, без вердикта {x["крупные без вердикта"]}; с долями проверяющего {x["с долями проверяющего"]["низ"] / size:.2f}-{x["с долями проверяющего"]["верх"] / size:.2f}')
    json.dump(res, open(L + 'strict-read.json', 'w'), ensure_ascii=False, indent=1)


def show(i, r, s, diff, rows=9):
    x = diff[i]; print(f'##### {i} {ix[i][1]} {x["когда"]} +{x["плюс"]} -{x["минус"]} | {" ".join((x["сообщение"] or "").split())[:160]}'); got = chain(f'{r}-{s}')
    for n, q in sorted(got.get(i, ())):
        mates = [m for j in got for m, z in got[j] if z == q and ix[j][1] != ix[i][1]]; need = lambda m: lab[r][m.split('.')[0]][int(m.split('.')[1]) - 1]['need'][:60]
        print(f'  [{r} {q}] «{need(n)}» вместе с:', '; '.join(f'{ix[m.split(".")[0]][1]} {m} «{need(m)}»' for m in mates[:4]))
    print('\n'.join('    ' + l[:130] for l in [l for f in x['файлы'] for l in f['строки'] if l.startswith('+')][:rows]))


if __name__ == '__main__':
    if sys.argv[1] == 'счёт': main()
    elif sys.argv[1] == 'выборка': b = load('verify/blind-sample.json'); assert [(x['список'], x['группа'], x['строка']) for x in b] == sample(), 'выборка не та'; print('выборка собрана заново и совпала:', len(b))
    else:
        diff = {x['id']: x for v in T.changes(HIST).values() for x in v}; s = sys.argv[2]; vol = {r: volumes(r, s) for r in 'AB'}; ids = sorted(set(vol['A']) | set(vol['B']), key=lambda i: -max(vol['A'].get(i, 0), vol['B'].get(i, 0)))
        for i in [i for i in ids if max(vol['A'].get(i, 0), vol['B'].get(i, 0)) >= FROM][int(sys.argv[3]):int(sys.argv[4])]:
            for r in 'AB':
                if i in vol[r]: show(i, r, s, diff)
