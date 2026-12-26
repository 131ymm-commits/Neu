"""ONION-01, пилот: счёты, придуманные после данных (в плане их нет, в отчёте они так и названы). Денег не стоят.
1. Стыки в теле: зовёт ли новая команда соседнюю команду отдельным процессом или берёт её модуль, сколько строк добавлено в common и в старые команды.
2. Нерешённые стыки по причинам, названным руками (review/by_hand.json): список сверяется с записями, лишних и забытых быть не должно.
3. Промахи переваривания: сколько из них - о том, чего нет в справке.
   Рядом - пары «задание - повтор» с разным исходом у ветвей: кто решил и отчего не решил другой.
4. Первая проверка уже написанного кода: первая проверка плана бывает сделана до того, как файл новой команды появился, и тогда доля пройденных ничего не говорит о черновике.
5. Место в цепочке: дешевле ли переваривать программу, когда тело уже больше. Каждая программа стояла на трёх разных местах из четырёх; у программы берётся наклон логарифма (строк, цены) по месту, интервал Стьюдента - по программам.
6. Цена тела к цене тех же четырёх программ, написанных с нуля по справке (по одному прогону на программу).
Запуск: python3 after.py ВЫХОД.json НАБОРЫ ПАПКА [ПАПКА ...]"""
import collections, glob, json, lzma, math, os, re, sys

import judge as J
from analyze import back, mean, spread
from pilot import docs

HAND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'review', 'by_hand.json')


def silent(word, text):
    """Справка молчит о ключе или имени: отдельным словом его там нет."""
    return re.search(r'(?<![\w-])' + re.escape(word) + r'(?![\w-])' if word[-1] != '(' else r'(?<!\w)' + re.escape(word), text) is None


def first(runs):
    """Первая проверка, при которой файл новой команды уже есть: доля открытых и закрытых, сколько прогонов прошли все открытые сразу."""
    q = [(s, i) for j, main in runs for s, i in [next(((s, i) for i, s in enumerate(j['снимки']) if main in s['файлы']), (None, 0))] if s]; share = lambda k: sum(sum(s[k]) / len(s[k]) for s, _ in q) / len(q)
    return {'прогонов': len(runs), 'первая проверка без кода': sum(i > 0 for _, i in q) + len(runs) - len(q), 'открытые': share('открытые'), 'закрытые': share('закрытые'), 'все открытые сразу': sum(all(s['открытые']) for s, _ in q), 'с написанным кодом': len(q)}


def slope(points):
    """Наклон логарифма по месту: точки (место, величина)."""
    x, y = [a for a, _ in points], [math.log(b) for _, b in points]; mx, my = mean(x), mean(y); return sum((a - mx) * (b - my) for a, b in zip(x, y)) / sum((a - mx) ** 2 for a in x)


def places(steps):
    """Во сколько раз меняются строки и цена с каждым следующим местом в цепочке."""
    what = {'строк добавлено': lambda r: r['строки']['добавлено'], 'строк добавлено в common': lambda r: r['строки по местам']['common'][0], 'цена': lambda r: r['цена']}; out = {}
    for g in ('все', *sorted({r['набор'] for r in steps})):
        by = collections.defaultdict(list)
        for r in steps:
            if g in ('все', r['набор']): by[r['программа']].append(r)
        out[g] = {k: back(spread([slope([(r['шаг'], f(r)) for r in v]) for v in by.values() if len({r['шаг'] for r in v}) > 1])) for k, f in what.items()}
    return out


def main(out, sets, dirs):
    hand = json.load(open(HAND)); joined, wrong, miss, steps, runs, scratch, pair = {}, {}, [], [], collections.defaultdict(list), {}, collections.defaultdict(dict)
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/runs/*.json.xz', recursive=True)):
            j = json.loads(lzma.open(p).read()); key = j['id']
            if j['фаза'] == 'join':
                main = f"{j['команда']}.py" if j['ветвь'] == 'переходник' else f"commands/{j['команда']}.py"; runs[j['модель'], j['ветвь']].append((j, main))
                if j['ветвь'] != 'переходник':
                    new = j['код'][main]; w = j['строки по местам']; near = [k[9:-3] for k in j['код'] if k.startswith('commands/') and k.endswith('.py') and k != main]
                    joined[f"{j['модель']} {key}"] = {'кто': f"{j['модель']} {j['ветвь']}", 'набор': j['набор'], 'ветвь': j['ветвь'], 'решено': j['решено'], 'зовёт соседа процессом': bool(re.search(r'subprocess|os\.exec|Popen|runpy', new)), 'берёт модуль соседа': any(re.search(rf'^\s*(?:from|import)\s+(?:commands\.)?{re.escape(n)}\b', new, re.M) for n in near), 'модулей common': len(set(re.findall(r'^\s*(?:from|import)\s+(common[\w.]*)', new, re.M))), 'добавлено в common': w['common'][0], 'добавлено в старые команды': w['старые команды'][0]}
                if j['ветвь'] != 'чужое тело' and 'haiku' in j['модель']:
                    pair[j['задание'], j['повтор']][j['ветвь']] = j['решено']
                    if not j['решено']: wrong[key] = j['ветвь']
            if j['фаза'] == 'build' and 'haiku' in j['модель']:
                steps.append(j); n = j['программа']; s = J.load_set(f'{sets}/sets/{n}.json.xz')['закрытые']
                for c, ok in zip(s, j['снимки'][-1]['закрытые']):
                    if not ok: miss.append({'шаг': key, 'программа': n, 'случай': c['id'], 'вид': c['kind'], 'вне справки': c['id'] in hand['вне справки'].get(n, {})})
            if j['фаза'] == 'scratch' and 'haiku' in j['модель']: scratch[j['программа']] = j['цена']
    lost, extra = sorted(set(wrong) - set(hand['стыки'])), sorted(set(hand['стыки']) - set(wrong)); assert not lost and not extra, ('разбор руками не сошёлся с записями', lost, extra)
    for n, words in hand['вне справки'].items():
        if n != 'что':
            for i, w in words.items(): assert w is None or silent(w, docs(n)), f'справка {n} знает {w}'
    why = {b: collections.Counter(c for k, v in hand['стыки'].items() if wrong[k] == b for c in v) for b in ('переходник', 'тело')}
    odd = [{'задание': t, 'повтор': r, 'решила ветвь': 'тело' if v['тело'] else 'переходник', 'отчего не решила другая': hand['стыки'][f"join-{t}-{'adapter' if v['тело'] else 'body'}-r{r}"]} for (t, r), v in sorted(pair.items()) if len(v) == 2 and v['тело'] != v['переходник']]
    res = {'стыки в теле': joined, 'сводка по телу': {k: {'стыков': len(v), 'зовут соседа процессом': sum(x['зовёт соседа процессом'] for x in v), 'берут модуль соседа': sum(x['берёт модуль соседа'] for x in v), 'опираются на соседа так или так': sum(x['зовёт соседа процессом'] or x['берёт модуль соседа'] for x in v), 'добавили в common': sum(x['добавлено в common'] > 0 for x in v), 'тронули старые команды': sum(x['добавлено в старые команды'] > 0 for x in v)} for k in sorted({q for x in joined.values() for q in (x['кто'], x['кто'] + ', ' + x['набор'])}) for v in [[x for x in joined.values() if k in (x['кто'], x['кто'] + ', ' + x['набор'])]]},
           'нерешённых': {b: sum(x == b for x in wrong.values()) for b in ('переходник', 'тело')}, 'причины нерешённых': {b: dict(c.most_common()) for b, c in why.items()}, 'пары с разным исходом': odd, 'промахи переваривания': miss, 'шагов переваривания': len(steps), 'закрытых случаев при переваривании': sum(j['закрытые'][1] for j in steps), 'промахов': len(miss), 'промахов вне справки': sum(m['вне справки'] for m in miss),
           'место в цепочке': places(steps), 'цена тела к цене с нуля': {g: mean([sum(j['цена'] for j in steps if (j['набор'], j['повтор']) == (g, r)) for r in sorted({j['повтор'] for j in steps if j['набор'] == g})]) / sum(scratch[p] for p in {j['программа'] for j in steps if j['набор'] == g}) for g in sorted({j['набор'] for j in steps})} if scratch else {},
           'первая проверка написанного кода': {f'{m} {b}': first(v) for (m, b), v in sorted(runs.items())}}
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1); print(json.dumps({k: v for k, v in res.items() if k not in ('стыки в теле', 'промахи переваривания')}, ensure_ascii=False, indent=0))


if __name__ == '__main__': main(sys.argv[1], sys.argv[2], sys.argv[3:])
