"""Проверка и сводка разметки записей journal/ERRORS.md: кто поймал ошибку и когда.
python3 tools/errors_markup.py docs/2026-12-15_kid_synthesis_errors.json [--json out.json]
Проверяет: каждая quote_who и quote_when — дословная подстрока своей записи; who, when, harm — из словаря файла.
Печатает счёт по who, по when и таблицу «кто × когда». Выход 1, если проверка не прошла."""
import collections, json, re, sys


def entries(path='journal/ERRORS.md'):
    ents, cur = {}, None
    for line in open(path, encoding='utf-8').read().split('\n'):
        m = re.match(r'^## №(\d+)\b', line)
        if m: cur = int(m.group(1)); ents.setdefault(cur, [])
        if cur is not None: ents[cur].append(line)
    return {k: '\n'.join(v) for k, v in ents.items()}


def main():
    a = sys.argv[1:]; out = None
    if '--json' in a: i = a.index('--json'); out = a[i + 1]; a = a[:i] + a[i + 2:]
    D = json.load(open(a[0], encoding='utf-8')); E = entries(); V = D['словарь']; rows = D['ошибки']
    bad = [(o['n'], o['sub'], k) for o in rows for k in ('quote_who', 'quote_when') if o['n'] not in E or o[k] not in E[o['n']]]
    bad += [(o['n'], o['sub'], k) for o in rows for k in ('who', 'when', 'harm') if o[k] not in V[k]]
    ct = collections.Counter((o['who'], o['when']) for o in rows)
    R = {'ошибок': len(rows), 'записей': len({o['n'] for o in rows}), 'не прошли проверку': bad,
         'кто': dict(collections.Counter(o['who'] for o in rows).most_common()),
         'когда': {w: sum(1 for o in rows if o['when'] == w) for w in V['when']},
         'вред': {w: sum(1 for o in rows if o['harm'] == w) for w in V['harm']},
         'кто × когда': {w: {x: ct[(w, x)] for x in V['when']} for w in V['who'] if any(ct[(w, x)] for x in V['when'])}}
    print(json.dumps({k: R[k] for k in ('ошибок', 'записей', 'не прошли проверку', 'кто', 'когда', 'вред')}, ensure_ascii=False))
    print('кто \\ когда | ' + ' | '.join(V['when']))
    for w, r in R['кто × когда'].items(): print(w, '|', ' | '.join(str(r[x]) for x in V['when']))
    if out: json.dump(R, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    sys.exit(1 if bad else 0)


if __name__ == '__main__':
    main()
