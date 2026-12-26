"""ONION-01, пилот: правила трат между платными заданиями (план, §8; совет 100). Решает скрипт, а не я: на вход - файлы прогонов, на выход - что платить дальше. Записано до трат.
  rules.py repeats ПАПКА_ТЕЛ ПАПКА_ПЕРВОГО_ПОВТОРА     - задания через запятую, которым платить повторы второй и третий (пусто - никому); пояснения - в stderr
  rules.py sonnet ПАПКА_ТЕЛ ПАПКИ_СТЫКОВ НАБОР [--left] - влезает ли тело Sonnet в остаток и какие ставить пределы"""
import argparse, collections, glob, json, lzma, os, sys

import total as Q
from pilot import CUT, LATIN, PAIRS, SETS
from purse import FIELDS, PRICE

HOLD, ENOUGH, FULL = .95, 9, 9      # пара программ цела; целых пар «задание - тело» из 18 на набор; полных пар первого повтора из 12
LOW, HIGH = 1 / 12, 11 / 12         # доля решённых прогонов, при которой трудность не годится: 2 и 22 из 24


def group(t): return 'yaml' if t[0] == 'Y' else 'разные'


def rows_of(folder): return [r for p in sorted(glob.glob(folder + '/**/summary.json', recursive=True)) for r in json.load(open(p))]


def whole(folder, repeats=3):
    """Ворота по телам, до первого стыка: у скольких пар «задание - тело» обе программы держат не меньше 0,95 закрытых случаев. Тело, которого нет, целых пар не даёт."""
    out = {}
    for g in SETS:
        n = 0
        for r in range(1, repeats + 1):
            f = f'{folder}/bodies/{LATIN[g]}-r{r}-4.json.xz'
            if not os.path.exists(f): continue
            ok = json.loads(lzma.open(f).read())['закрытые']; n += sum(all(sum(ok[p]) >= HOLD * len(ok[p]) for p in PAIRS[t]) for t in PAIRS if group(t) == g)
        out[g] = {'целых пар': n, 'из': 6 * repeats, 'платить повторы': n >= ENOUGH}
    return out


def first(rows):
    """Остановка на полпути: доля решённых среди прогонов полных пар первого повтора, обе ветви вместе. Ветвей не видит и не печатает."""
    by = collections.defaultdict(dict)
    for r in rows:
        if r.get('фаза') == 'join' and r['повтор'] == 1 and r['конец'] not in CUT: by[r['задание']][r['ветвь']] = r['решено']
    pairs = [v for v in by.values() if len(v) == 2]; n = 2 * len(pairs); k = sum(sum(v.values()) for v in pairs)
    say = 'не определено: достроить первый повтор' if len(pairs) < FULL else 'почти ничего не решено' if k <= LOW * n + 1e-9 else 'почти всё решено' if k >= HIGH * n - 1e-9 else 'трудность годится'
    return {'полных пар': len(pairs), 'прогонов': n, 'решено': k, 'ответ': say}


def repeats(bodies, joined):
    w, f = whole(bodies), first(rows_of(joined)); pay = [t for t in PAIRS if f['ответ'] == 'трудность годится' and w[group(t)]['платить повторы']]; return w, f, pay


def at(model, tokens):
    """Те же токены по ценам другой модели, без правила Haiku о 100 тысячах."""
    p = PRICE[model]; return sum(tokens[k] * p[n] for k, n in zip(FIELDS, ('вход', 'запись', 'чтение', 'выход'))) / 1e6


def sonnet(bodies, joins, g, left, model='claude-sonnet-5-6'):
    """Формула инженера, совет 100, п. 10. P - самая дорогая из цепочек Haiku этого набора по ценам Sonnet; H - стыки Haiku в новом теле с запасом 1,3; начинать, если остаток не меньше 1,5 P + H."""
    steps = [r for r in rows_of(bodies) if r.get('фаза') == 'build' and r['набор'] == g and r['конец'] not in CUT]; chain = collections.Counter(); one = [at(model, r['токены']) for r in steps]
    for r, x in zip(steps, one): chain[r['повтор']] += x
    got = [r for d in joins for r in rows_of(d) if r.get('фаза') == 'join' and r['набор'] == g and r['конец'] not in CUT]; mine = [r['цена'] for r in got if r['ветвь'] == 'тело']; times = max((r['повтор'] for r in got if r['ветвь'] == 'переходник'), default=0)
    P = max(chain.values()); H = sum(mine) / len(mine) * 6 * times * 1.3; need = 1.5 * P + H
    return {'набор': g, 'остаток': round(left, 4), 'P': round(P, 4), 'H': round(H, 4), 'нужно': round(need, 4), 'начинать': left >= need, 'повторов у чужого тела': times, 'предел цепочки': int(100 * (left - H)) / 100, 'предел шага': round(max(1.5, 2 * max(one)), 2)}


def main():
    ap = argparse.ArgumentParser(); s = ap.add_subparsers(dest='what', required=True); a = s.add_parser('repeats'); a.add_argument('bodies'); a.add_argument('joined'); a = s.add_parser('sonnet'); a.add_argument('bodies'); a.add_argument('joins'); a.add_argument('group'); a.add_argument('--left', type=float, default=None); a = ap.parse_args()
    if a.what == 'repeats':
        w, f, pay = repeats(a.bodies, a.joined); print('ворота по телам', json.dumps(w, ensure_ascii=False), '\nпервый повтор', json.dumps(f, ensure_ascii=False), '\nплатить повторы 2-3:', ','.join(pay) or 'никому', file=sys.stderr); print(','.join(pay))
        if f['полных пар'] < FULL: sys.exit(3)
    else:
        lost = Q.HERE + '/lost.json'; left = a.left if a.left is not None else Q.STOP - sum(Q.spent('gha_out', json.load(open(lost)) if os.path.exists(lost) else {}).values()); print(json.dumps(sonnet(a.bodies, a.joins.split(','), a.group, left), ensure_ascii=False))


if __name__ == '__main__': main()
