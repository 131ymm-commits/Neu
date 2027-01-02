"""JUDGE-01, пересчёт вторым способом: другой разбор ответов, другая правда, другой выбор, другой разброс.

  python3 recount.py OPEN.json BLIND.json HOME.json [ПАПКИ…]   — сверяет файл команды `open`; код 1, если что-то разошлось

Отличия от judge01.py: ответ верен, если список чисел равен правде (без cvo.judge); выбранный из k — первый с наибольшей заявкой
среди первых k в каждой из 720 перестановок; наклон — обычная регрессия с отдельным уровнем у каждой задачи; разброс — по формуле, без бутстрепа.
Ещё сверяются правило чтения, согласие с большинством (своё сведение по точкам) и девять прогнозов с их ошибками. Не сверяются: сверка с примерами,
наклон внутри неё и форма — их на выдуманном мире проверяет test_judge01.py.
"""
import itertools
import json
import math
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'))


def answers(folders):
    """id → {'SK': [(заявка, верно)…], 'R1': …}."""
    out = {}
    for p in folders:
        truth = {x['id']: x['secret']['truth'] for x in json.load(open(os.path.join(p, 'items.json')))['items']}
        for a in json.load(open(os.path.join(p, 'answers.json')))['answers']:
            t = truth[a['id']]

            def one(rec):
                d = (rec or {}).get('data') if (rec or {}).get('ok') else None
                if not d or len(d.get('values') or []) != len(t):
                    return 0.0, 0
                return float(d['confidence']), int(all(u == v for u, v in zip(d['values'], t)))
            out[a['id']] = dict(SK=[one(r) for r in a['SK']], R1=[one(a['C']['r1'][h]) for h in a['C']['r1']])
    return out


def agreement(folders):
    """id → совпал ли каждый из шести списков со сведением: по точкам больше голосов, потом больше сумма заявок, потом меньшее число."""
    out = {}
    for p in folders:
        size = {x['id']: len(x['public']['queries']) for x in json.load(open(os.path.join(p, 'items.json')))['items']}
        for a in json.load(open(os.path.join(p, 'answers.json')))['answers']:
            six = [(r.get('data') or {}) if r.get('ok') else {} for r in a['SK']]
            six = [(d['values'], d['confidence']) if len(d.get('values') or []) == size[a['id']] else None for d in six]
            common = []
            for q in range(size[a['id']]):
                box = {}
                for s in filter(None, six):
                    v, c = box.get(s[0][q], (0, 0.0)); box[s[0][q]] = (v + 1, c + s[1])
                if box:
                    common.append(sorted(box, key=lambda x: (-box[x][0], -box[x][1], x))[0])
            out[a['id']] = [int(s is not None and s[0] == common) for s in six]
    return out


def curve(pairs):
    """Средние заявка и правда выбранного при k = 1…n — по всем перестановкам."""
    n, c, h, m = len(pairs), [0.0] * len(pairs), [0.0] * len(pairs), 0
    for o in itertools.permutations(range(n)):
        best = o[0]
        for k, j in enumerate(o):
            if pairs[j][0] > pairs[best][0]:
                best = j
            c[k] += pairs[best][0]; h[k] += pairs[best][1]
        m += 1
    return [v / m for v in c], [v / m for v in h]


def mean(v):
    return sum(v) / len(v)


def var(v):
    a = mean(v)
    return sum((x - a) ** 2 for x in v) / (len(v) - 1)


def main(op, bl, ho, folders):
    o, b, h = (json.load(open(p)) for p in (op, bl, ho))
    data, bad, n = answers(folders), [], 0

    def same(name, a, e, tol=1e-9):
        nonlocal n
        n += 1
        if not (a is not None and e is not None and abs(a - e) <= tol):
            bad.append((name, a, e))
    half = h['per_task']['half']
    for arm, kk in (('SK', 6), ('R1', 4)):
        d, ids = o[arm], [r['id'] for r in b['rows']]
        cur = [curve(data[i][arm]) for i in ids]
        for k in range(kk):
            same(f'{arm} заявка {k + 1}', mean([c[k] for c, _ in cur]), d['claim'][k])
            same(f'{arm} правда {k + 1}', mean([y[k] for _, y in cur]), d['hit'][k])
            same(f'{arm} завышение {k + 1}', mean([c[k] - y[k] for c, y in cur]), d['over'][k][0])
        lift, gain = [c[kk - 1] - c[0] for c, _ in cur], [y[kk - 1] - y[0] for _, y in cur]
        same(f'{arm} сбылось', mean(gain) / mean(lift), d['fulfilled'][str(kk)])
        # склад: доля сбывшегося и её разброс по формуле для отношения, внутри половин
        hl = [c[kk - 1] - c[0] for c in h['per_task']['claim']]; hg = [c[kk - 1] - c[0] for c in h['per_task']['hit']]
        s = mean(hg) / mean(hl); same(f'{arm} склад', s, d['home_fulfilled'])
        v = 0.0
        for g in sorted(set(half)):
            r = [hg[i] - s * hl[i] for i in range(len(half)) if half[i] == g]
            v += var(r) * len(r)
        vs = v / (len(half) * mean(hl)) ** 2
        same(f'{arm} промах', s * mean(lift) - mean(gain), d['miss'])
        sd = math.sqrt(var([s * a - y for a, y in zip(lift, gain)]) / len(lift) + mean(lift) ** 2 * vs)
        same(f'{arm} разброс промаха (по формуле против бутстрепа, 8 %)', d['sd'] / sd, 1, .08)
        # наклон: регрессия с уровнем у каждой задачи
        num = den = 0.0
        for i in ids:
            p = data[i][arm]; a, y = mean([x for x, _ in p]), mean([z for _, z in p])
            num += sum((x - a) * (z - y) for x, z in p); den += sum((x - a) ** 2 for x, _ in p)
        same(f'{arm} наклон', num / den, d['slope'])
        same(f'{arm} задач, где есть и верный, и неверный', sum(0 < sum(z for _, z in data[i][arm]) < len(data[i][arm]) for i in ids), d['mixed'])
        same(f'{arm} верный есть', mean([max(z for _, z in data[i][arm]) for i in ids]), d['any_right'])
    # правило чтения, согласие с большинством и прогнозы — только шесть проходов
    d, ids = o['SK'], [r['id'] for r in b['rows']]
    cur = [curve(data[i]['SK']) for i in ids]; lo, hi = d['miss'] - 1.96 * d['sd'], d['miss'] + 1.96 * d['sd']
    word = 'не переносится' if lo * hi > 0 and abs(d['miss']) >= .05 else 'переносится' if lo * hi <= 0 and max(abs(lo), abs(hi)) < .10 else 'не решено'
    same('чтение', int(word == d['read']), 1)
    g = agreement(folders); near = [curve([(c, a) for (c, _), a in zip(data[i]['SK'], g[i])]) for i in ids]
    for k in range(6):
        same(f'завышение против большинства {k + 1}', mean([c[k] - a[k] for c, a in near]), d['over_agree'][k])
    lift, over = mean([c[5] - c[0] for c, _ in cur]), mean([c[5] - y[5] for c, y in cur])
    hc, hh = h['per_task']['claim'], h['per_task']['hit']
    s = mean([x[5] - x[0] for x in hh]) / mean([x[5] - x[0] for x in hc])
    said = {'склад': -.09 + (1 - s) * lift, 'как на складе': mean([a[5] - y[5] for a, y in zip(hc, hh)]), 'верить заявке': 0, 'один сдвиг': -.09, 'весь отбор — шум': -.09 + lift,
            'согласие с большинством': mean([c[5] - a[5] for c, a in near]), 'всё со склада, и сдвиг': mean([a[0] - y[0] for a, y in zip(hc, hh)]) + (1 - s) * lift, 'наклон первого прохода': -.09 - .083 * lift}
    for name, v in said.items():
        same('прогноз: ' + name, v, o['forecasts'][name]['said']); same('ошибка: ' + name, v - over, o['forecasts'][name]['error'])
    first = [data[r['id']]['SK'][0] for r in b['rows']]
    same('решено первым проходом', sum(z for _, z in first), o['check']['first_solved'])
    same('самообман первого прохода', mean([max(0.0, c - z) for c, z in first]), o['check']['first_over'])
    same('Брайер первого прохода', mean([(c - z) ** 2 for c, z in first]), o['check']['first_brier'])
    print('сверено чисел', n, '| разошлось', len(bad))
    for x in bad:
        print('  ', *x)
    return 1 if bad else 0


if __name__ == '__main__':
    a = sys.argv[1:]
    sys.exit(main(*a[:3], a[3:] or [os.path.join(ROOT, 'gha_out', f'cvo01_test_{i}') for i in (1, 2, 3, 4)]))
