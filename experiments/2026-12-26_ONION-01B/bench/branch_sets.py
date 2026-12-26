"""ONION-01B, шаг 2: наборы двух ветвей. Входы одни и те же; ответы ветви «точно» дают исходные программы (образ orig), ветви «правило» - эталон (образ one).
Набор программы: случаи пилота с их прежним делением (без ключей и имён, которых нет в справке) и общие входы из shared_docs.py. Модель здесь не вызывается.
Случай берётся, только если в обеих ветвях ответ повторился при двух значениях PYTHONHASHSEED, не завис и не длиннее 8 КБ.
Запуск на раннере: python3 branch_sets.py НАБОРЫ_ПИЛОТА ВЫХОД"""
import collections, hashlib, json, lzma, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '../../2026-12-25_ONION-01/bench')]
import base64, box as B, judge as J, sets as S, shared_docs as D      # noqa: E402

BRANCH = {'точно': ('exact', 'orig'), 'правило': ('rule', 'one')}; FOUR = ('shyaml', 'cfn-flip', 'remarshal', 'yamale')
# случаи пилота о том, чего нет в справке: 9 из 11 промахов переваривания вышли из-за таких (отчёт пилота, §9); открытый 096 убран по той же причине
BEYOND = {'remarshal': {'096', '092', '095', '051', '094', '091'}, 'yamale': {'077', '078'}}
enc = lambda x: None if x is None else base64.b64encode(x.encode()).decode()


def inputs(program, pilot):
    """[(часть, случай без ответа)]: общие входы нумеруются с 900, чтобы не совпасть с номерами пилота."""
    out = [(part, {k: c[k] for k in ('id', 'kind', 'args', 'stdin', 'files')}) for part in ('открытые', 'закрытые') for c in pilot[part] if c['id'] not in BEYOND.get(program, ())]
    for i, c in enumerate(D.cases(program)): out.append(('открытые' if c['open'] else 'закрытые', {'id': str(900 + i), 'kind': c['kind'], 'args': c['args'], 'stdin': enc(c['stdin']), 'files': {k: enc(v) for k, v in c['files'].items()}}))
    ids = [c['id'] for _, c in out]; assert len(set(ids)) == len(ids), 'номера повторяются'; keys = [S.key(c) for _, c in out]; assert len(set(keys)) == len(keys), 'входы повторяются'
    return out


def both(program, rows, box):
    """Ответы двух ветвей; случай, негодный хотя бы в одной, выпадает из обеих."""
    got, notes = {}, {}
    for b, (_, image) in BRANCH.items(): good, _, notes[b] = S.truth(box, image, None, [program], [c for _, c in rows], program); got[b] = {c['id']: c for c in good}
    keep = set.intersection(*map(set, got.values())); return {b: {part: [g[c['id']] for q, c in rows if q == part and c['id'] in keep] for part in ('открытые', 'закрытые')} for b, g in got.items()}, notes


def report(program, pilot, sets, notes):
    same = lambda a, b: (a['stdout'], a['code']) == (b['stdout'], b['code']); old = {c['id']: c for part in ('открытые', 'закрытые') for c in pilot[part]}; r = {'выпали': notes}
    for part in ('открытые', 'закрытые'):
        a, b = sets['точно'][part], sets['правило'][part]; shared = [i for i, c in enumerate(a) if c['kind'].startswith('общий/')]
        r[part] = {'случаев': len(a), 'из них общих': len(shared), 'ответ зависит от ветви': sum(not same(x, y) for x, y in zip(a, b)), 'из них общих зависит': sum(not same(a[i], b[i]) for i in shared), 'зависит по видам': dict(collections.Counter(x['kind'] for i, (x, y) in enumerate(zip(a, b)) if i in shared and not same(x, y))),
                   'код не 0': {n: sum(c['code'] != 0 for c in v) for n, v in (('точно', a), ('правило', b))}}
    r['ответ первой ветви не тот, что в пилоте'] = [c['id'] for part in ('открытые', 'закрытые') for c in sets['точно'][part] if c['id'] in old and not same(c, old[c['id']])]; return r


def main(src, out, box=None, programs=FOUR):
    box = box or B.Docker(); rep = {}; bad = []
    for p in programs:
        pilot = J.load_set(f'{src}/{p}.json.xz'); rows = inputs(p, pilot); sets, notes = both(p, rows, box); rep[p] = r = report(p, pilot, sets, notes); print(p, json.dumps(r, ensure_ascii=False), flush=True)
        if r['ответ первой ветви не тот, что в пилоте'] or any(notes.values()): bad.append(p)
        for b, (en, _) in BRANCH.items():
            blob = json.dumps({'имя': p, 'род': 'программа', 'ветвь': b, **sets[b], 'запас': []}, ensure_ascii=False, sort_keys=True).encode(); os.makedirs(f'{out}/{en}/sets', exist_ok=True); open(f'{out}/{en}/sets/{p}.json.xz', 'wb').write(lzma.compress(blob, preset=9)); r.setdefault('sha256', {})[b] = hashlib.sha256(blob).hexdigest()
    json.dump(rep, open(f'{out}/sets-report.json', 'w'), ensure_ascii=False, indent=1); print('ИТОГ:', 'замечания: ' + ', '.join(bad) if bad else 'ответы первой ветви - как в пилоте, все случаи повторились в обеих ветвях'); return rep


if __name__ == '__main__': main(*sys.argv[1:3])
