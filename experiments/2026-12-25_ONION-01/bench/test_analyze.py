"""Проверка разбора на выдуманных строках с известным ответом: знак и величина разницы, обрывы, окупаемость, двойной прогон."""
import json, math, os, sys, tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import analyze as Z


def row(t, b, r, solved, cost, end='модель закончила', phase='join', **k):
    return {'id': f'{phase}-{t}-{b}-{r}', 'фаза': phase, 'набор': 'yaml', 'задание': t, 'ветвь': b, 'повтор': r, 'модель': 'м', 'конец': end, 'цена': cost, 'вызовов API': 5, 'вызовов инструментов': 6, 'проверок': 2, 'токены': {'output_tokens': 10}, 'секунд': 1,
            'открытые': [12, 12], 'закрытые': [60 if solved else 45, 60], 'сломано старых': {}, 'решено': solved, 'кривая': [[.5, .4], [1.0, 1.0 if solved else .75]], 'строки': {'добавлено': 100, 'убрано': 0, 'строк было': 0, 'строк стало': 100}, **k}


rows = []
for i in range(12):
    for r in range(3): rows += [row(f'T{i}', 'переходник', r, i < 4, .04 * (1 + i)), row(f'T{i}', 'тело', r, i < 7, .02 * (1 + i))]      # тело: +3 задания из 12, вдвое дешевле
j = Z.joins(rows); d = j['тело минус переходник']
assert abs(d['решено']['точка'] - .25) < 1e-12 and d['решено']['от'] > 0, d; assert abs(d['цена, во сколько раз']['точка'] - .5) < 1e-9 and abs(d['доля закрытых']['точка'] - .25 * .25) < 1e-12, d
assert j['пар'] == 36 and j['заданий без различия (все или ни одного в обеих ветвях)'] == 9 and j['ветви']['тело']['решено'] == 21, j
swap = Z.joins([{**x, 'ветвь': 'тело' if x['ветвь'] == 'переходник' else 'переходник'} for x in rows])['тело минус переходник']; assert abs(swap['решено']['точка'] + .25) < 1e-12 and abs(swap['цена, во сколько раз']['точка'] - 2) < 1e-9
cut = [dict(x) for x in rows]; cut[0]['конец'] = 'кошелёк'; k = Z.joins(cut); assert k['пар'] == 35 and k['оборвано стендом'] == 1 and k['ветви']['переходник']['прогонов'] == 35
assert Z.need(.45, .25) == math.ceil((2.8 * .45 / .25) ** 2) == 26
c = Z.curves(rows)['join']; assert c['первая проверка'] == [.5, .4] and c['все открытые прошли, закрытые не все'] == 72 - 33 and c['все открытые прошли'] == 72, c
b = [row(p, None, 1, True, .5, phase='build', набор='yaml', шаг=i + 1, программа=p) for i, p in enumerate('абвг')]; body = {('yaml', 1, 4): {'закрытые': {'а': [True, True], 'б': [True, False], 'в': [True], 'г': [True]}, 'строк тела': 300, 'строк common': 200, 'строк исходников': 400, 'дословно из исходников': .1}}
u = Z.builds(b, body); assert u['цена тела'] == 2.0 and u['тело к исходникам'] == .75 and u['программ в телах, прошедших все закрытые'] == [3, 4], u
p = Z.prices(rows + b, j, u); a = .04 * 6.5; assert abs(p['окупаемость']['стыков до окупаемости'] - 2 / (a / 2)) < 1e-9 and abs(p['за тысячу добавленных строк']['переваривание'] - 5) < 1e-9, p
assert Z.prices(rows + b, Z.joins([{**x, 'цена': .1} for x in rows]), u)['окупаемость']['стыков до окупаемости'] is None
with tempfile.TemporaryDirectory() as t:
    json.dump(rows + b, open(t + '/summary.json', 'w')); json.dump({'предел': 1, 'потрачено': .3, 'строки': [{'вид': 'вызов', 'цена': .1, 'резерв': .2, 'usage': {'input_tokens': 1, 'cache_creation_input_tokens': 2, 'cache_read_input_tokens': 3, 'output_tokens': 4}}, {'вид': 'связь', 'цена': .2, 'резерв': .2, 'usage': None}]}, open(t + '/purse.json', 'w'))
    Z.main(t + '/pilot.json', [t]); z = json.load(open(t + '/pilot.json')); assert z['целость']['папки'][t]['цена выше резерва'] == 0 and z['целость']['папки'][t]['сумма строк'] == .3
    os.mkdir(t + '/2'); json.dump(rows[:1], open(t + '/2/summary.json', 'w'))
    try: Z.load([t]); raise SystemExit('двойной прогон не пойман')
    except AssertionError as e: assert 'дважды' in str(e)
print('разбор: проверки пройдены')
