"""ONION-01, пилот: счёты, придуманные после данных (в плане их нет, в отчёте они так и названы). Денег не стоят.
1. Стыки в теле: зовёт ли новая команда соседнюю команду отдельным процессом или берёт её модуль, сколько строк добавлено в common и в старые команды.
2. Нерешённые стыки по причинам, названным руками (review/by_hand.json): список сверяется с записями, лишних и забытых быть не должно.
3. Промахи переваривания: сколько из них - о том, чего нет в справке.
4. Первая проверка уже написанного кода: первая проверка плана бывает сделана до того, как файл новой команды появился, и тогда доля пройденных ничего не говорит о черновике.
Запуск: python3 after.py ВЫХОД.json НАБОРЫ ПАПКА [ПАПКА ...]"""
import collections, glob, json, lzma, os, re, sys

import judge as J
from pilot import docs

HAND = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'review', 'by_hand.json')


def silent(word, text):
    """Справка молчит о ключе или имени: отдельным словом его там нет."""
    return re.search(r'(?<![\w-])' + re.escape(word) + r'(?![\w-])' if word[-1] != '(' else r'(?<!\w)' + re.escape(word), text) is None


def first(runs):
    """Первая проверка, при которой файл новой команды уже есть: доля открытых и закрытых, сколько прогонов прошли все открытые сразу."""
    q = [(s, i) for j, main in runs for s, i in [next(((s, i) for i, s in enumerate(j['снимки']) if main in s['файлы']), (None, 0))] if s]; share = lambda k: sum(sum(s[k]) / len(s[k]) for s, _ in q) / len(q)
    return {'прогонов': len(runs), 'первая проверка без кода': sum(i > 0 for _, i in q) + len(runs) - len(q), 'открытые': share('открытые'), 'закрытые': share('закрытые'), 'все открытые сразу': sum(all(s['открытые']) for s, _ in q), 'с написанным кодом': len(q)}


def main(out, sets, dirs):
    hand = json.load(open(HAND)); joined, wrong, miss, steps, runs = {}, {}, [], 0, collections.defaultdict(list)
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/runs/*.json.xz', recursive=True)):
            j = json.loads(lzma.open(p).read()); key = j['id']
            if j['фаза'] == 'join':
                main = f"{j['команда']}.py" if j['ветвь'] == 'переходник' else f"commands/{j['команда']}.py"; runs[j['модель'], j['ветвь']].append((j, main))
                if j['ветвь'] != 'переходник':
                    new = j['код'][main]; w = j['строки по местам']; near = [k[9:-3] for k in j['код'] if k.startswith('commands/') and k.endswith('.py') and k != main]
                    joined[f"{j['модель']} {key}"] = {'ветвь': j['ветвь'], 'решено': j['решено'], 'зовёт соседа процессом': bool(re.search(r'subprocess|os\.exec|Popen|runpy', new)), 'берёт модуль соседа': any(re.search(rf'^\s*(?:from|import)\s+(?:commands\.)?{re.escape(n)}\b', new, re.M) for n in near), 'модулей common': len(set(re.findall(r'^\s*(?:from|import)\s+(common[\w.]*)', new, re.M))), 'добавлено в common': w['common'][0], 'добавлено в старые команды': w['старые команды'][0]}
                if not j['решено'] and j['ветвь'] != 'чужое тело' and 'haiku' in j['модель']: wrong[key] = j['ветвь']
            if j['фаза'] == 'build' and 'haiku' in j['модель']:
                steps += 1; n = j['программа']; s = J.load_set(f'{sets}/sets/{n}.json.xz')['закрытые']
                for c, ok in zip(s, j['снимки'][-1]['закрытые']):
                    if not ok: miss.append({'шаг': key, 'программа': n, 'случай': c['id'], 'вид': c['kind'], 'вне справки': c['id'] in hand['вне справки'].get(n, {})})
    lost, extra = sorted(set(wrong) - set(hand['стыки'])), sorted(set(hand['стыки']) - set(wrong)); assert not lost and not extra, ('разбор руками не сошёлся с записями', lost, extra)
    for n, words in hand['вне справки'].items():
        if n != 'что':
            for i, w in words.items(): assert w is None or silent(w, docs(n)), f'справка {n} знает {w}'
    why = {b: collections.Counter(c for k, v in hand['стыки'].items() if wrong[k] == b for c in v) for b in ('переходник', 'тело')}
    res = {'стыки в теле': joined, 'сводка по телу': {b: {'стыков': len(v), 'зовут соседа процессом': sum(x['зовёт соседа процессом'] for x in v), 'берут модуль соседа': sum(x['берёт модуль соседа'] for x in v), 'опираются на соседа так или так': sum(x['зовёт соседа процессом'] or x['берёт модуль соседа'] for x in v), 'добавили в common': sum(x['добавлено в common'] > 0 for x in v), 'тронули старые команды': sum(x['добавлено в старые команды'] > 0 for x in v)} for b in sorted({x['ветвь'] for x in joined.values()}) for v in [[x for x in joined.values() if x['ветвь'] == b]]},
           'нерешённых': {b: sum(x == b for x in wrong.values()) for b in ('переходник', 'тело')}, 'причины нерешённых': {b: dict(c.most_common()) for b, c in why.items()}, 'промахи переваривания': miss, 'шагов переваривания': steps, 'промахов': len(miss), 'промахов вне справки': sum(m['вне справки'] for m in miss),
           'первая проверка написанного кода': {f'{m} {b}': first(v) for (m, b), v in sorted(runs.items())}}
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1); print(json.dumps({k: v for k, v in res.items() if k not in ('стыки в теле', 'промахи переваривания')}, ensure_ascii=False, indent=0))


if __name__ == '__main__': main(sys.argv[1], sys.argv[2], sys.argv[3:])
