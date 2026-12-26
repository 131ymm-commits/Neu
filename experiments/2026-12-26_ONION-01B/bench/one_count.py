"""ONION-01B: проверка эталона второй ветви (one/_one.py) и счёт, сколько ответов меняет каждое правило. Работает на раннере, модель не вызывается.
1. Все правила выключены - ответы обязаны совпасть с исходными программами на всех случаях пилота, до байта и кода выхода.
2. Каждое правило отдельно, все без одного, все вместе: сколько ответов изменилось. Всё вместе - дважды, с разным PYTHONHASHSEED.
3. Каждый изменившийся ответ обязан быть объяснён: его меняет хотя бы одно правило поодиночке, или он пропадает, если хотя бы одно правило выключить.
Запуск: python3 one_count.py ПАПКА_НАБОРОВ ВЫХОД.json.xz"""
import json, lzma, os, sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE + '/one', os.path.join(HERE, '../../2026-12-25_ONION-01/bench')]
from _one import RULES      # noqa: E402
PARTS = ('открытые', 'закрытые', 'запас')


def plans(program):
    r = RULES[program]; out = {'нет правил': ()}
    out.update({f'только {x}': (x,) for x in r})
    if len(r) > 2: out.update({f'без {x}': tuple(y for y in r if y != x) for x in r})
    return {**out, 'все': r, 'все, второй раз': r}


def same(a, b): return not a['timeout'] and not b['timeout'] and (a['out'], a['code']) == (b['out'], b['code'])


def count(program, cases, res):
    """cases: [{id, часть, stdout, code}]; res: {план: {id: ответ}}. Возвращает счёт по планам и список изменившихся ответов."""
    truth = {c['id']: {'out': c['stdout'], 'code': c['code'], 'timeout': False} for c in cases}; main = [c['id'] for c in cases if c['часть'] != 'запас']; changed = {}
    for plan, r in res.items(): changed[plan] = {i for i in truth if not same(truth[i], r[i])}
    rules = RULES[program]; one = 'только ' if len(rules) > 1 else None
    why = {i: [x for x in rules if i in changed.get(f'только {x}', ())] or ['вместе: ' + ', '.join(x for x in rules if f'без {x}' in changed and i not in changed[f'без {x}'])] for i in changed['все']}
    out = {'случаев': len(main), 'случаев с запасом': len(truth), 'изменилось': {p: [sum(i in v for i in main), len(v)] for p, v in changed.items()}, 'эталон не повторился': sum(not same(res['все'][i], res['все, второй раз'][i]) for i in truth),
           'без объяснения': sorted(i for i, w in why.items() if w == ['вместе: ']), 'зависли': sorted({i for r in res.values() for i, x in r.items() if x['timeout']})}
    rows = [{'id': c['id'], 'часть': c['часть'], 'args': c['args'], 'kind': c['kind'], 'stdin': c['stdin'], 'files': c['files'], 'было': c['stdout'], 'код был': c['code'], 'стало': res['все'][c['id']]['out'], 'код стал': res['все'][c['id']]['code'], 'ошибка': res['все'][c['id']]['err'][-300:], 'правила': why[c['id']]} for c in cases if c['id'] in changed['все']]
    return out, rows


def main(sets, out, box=None, programs=tuple(RULES)):
    import box as B, judge as J
    box = box or B.Docker(); res = {}; bad = []
    for p in programs:
        d = J.load_set(f'{sets}/{p}.json.xz'); cases = [{**c, 'часть': part} for part in PARTS for c in d[part]]; plan = plans(p)
        def go(item): name, rules = item; return name, {r['id']: r for r in box.cases('one', None, {'cmd': [p], 'env': {'PYTHONHASHSEED': '1' if 'второй' in name else '0', 'ONE_RULES': ','.join(rules)}, 'procs': 4, 'timeout': 20, 'cases': [J.bare(c) for c in cases]}, timeout=1800)}
        with ThreadPoolExecutor(2) as ex: got = dict(ex.map(go, plan.items()))
        o, rows = count(p, cases, got); res[p] = {'счёт': o, 'ответы': rows}; print(p, json.dumps(o, ensure_ascii=False), flush=True)
        if o['изменилось']['нет правил'][1] or o['эталон не повторился'] or o['без объяснения'] or o['зависли']: bad.append(p)
        if o['изменилось']['нет правил'][1]: print('  БЕЗ ПРАВИЛ ОТЛИЧАЕТСЯ:', [(c['id'], c['args'], c['code'], got['нет правил'][c['id']]['code'], got['нет правил'][c['id']]['err'][-200:]) for c in cases if not same({'out': c['stdout'], 'code': c['code'], 'timeout': False}, got['нет правил'][c['id']])][:5])
    with lzma.open(out, 'wt') as f: json.dump(res, f, ensure_ascii=False)
    print('ИТОГ:', 'замечания у ' + ', '.join(bad) if bad else 'эталон без правил равен исходным, повторяется, все перемены объяснены'); return res


if __name__ == '__main__': main(sys.argv[1], sys.argv[2])
