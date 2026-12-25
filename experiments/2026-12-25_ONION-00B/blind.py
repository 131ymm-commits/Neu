#!/usr/bin/env python3
"""ONION-00B: слепой список для читателя «свой код, чужой или порождённый».
blind.py список <largest.json> <recount.json> <папка>     list.tsv (для читателя: номер, программа, путь, строк) и key.json (откуда строка; читателю не даётся)
blind.py итог <папка> <answers.json>                      marks.json для marked.py и сводка: где читатель не согласен со счётом
Строки трёх видов вперемешку: крупнейшие правки, крупнейшие файлы начала окна (то и другое счёт признал своим) и крупнейшие файлы, которые счёт исключил."""
import collections, json, os, random, sys
SAY = ('свой', 'чужой', 'порождённый', 'неясно')

def build(L, C, n_out=200):
    rows = [dict(r, что='правка', n=r['строк_в_файле']) for r in L['правки'] if r['путь']] + [dict(r, что='файл', n=r['строк']) for r in L['файлы']]
    out = [dict(что='вне счёта', род=o['kind'], программа=o['id'], путь=p, счёл=k, было=a, добавлено=b, n=max(a, b)) for o in C if not o.get('err') for k, p, a, b in o['крупнейшее_вне'] if max(a, b)]
    rows += sorted(out, key=lambda r: (-r['n'], r['программа'], r['путь']))[:n_out]; random.Random(20261225).shuffle(rows); return {str(i): r for i, r in enumerate(rows, 1)}

def score(K, A):
    bad = [i for i in K if A.get(i, [None])[0] not in SAY]; assert not bad, f'нет ответа: {bad[:9]}'
    marks = [{k: v for k, v in K[i].items() if k != 'n'} | dict(почему=': '.join(A[i][:2])) for i in K if K[i]['что'] != 'вне счёта' and A[i][0] in ('чужой', 'порождённый')]
    T = collections.defaultdict(lambda: [0, 0])
    for i in K: t = T[K[i]['что'] + (', счёл ' + K[i]['счёл'] if 'счёл' in K[i] else ''), A[i][0]]; t[0] += 1; t[1] += K[i]['n']
    return marks, {f'{a} -> {b}': v for (a, b), v in sorted(T.items())}, [dict(K[i], читатель=A[i]) for i in K if K[i]['что'] == 'вне счёта' and A[i][0] == 'свой']

if __name__ == '__main__':
    if sys.argv[1] == 'список':
        L, C, d = json.load(open(sys.argv[2])), json.load(open(sys.argv[3])), sys.argv[4]; os.makedirs(d, exist_ok=True); K = build(L, C); json.dump(K, open(os.path.join(d, 'key.json'), 'w'), ensure_ascii=False, indent=0)
        open(os.path.join(d, 'list.tsv'), 'w').write('номер\tпрограмма\tпуть\tстрок\n' + ''.join(f"{i}\t{r['программа']}\t{r['путь']}\t{r['n']}\n" for i, r in K.items())); print('строк', len(K), dict(collections.Counter(r['что'] for r in K.values())))
    else:
        d = sys.argv[2]; M, T, back = score(json.load(open(os.path.join(d, 'key.json'))), json.load(open(sys.argv[3]))); json.dump(M, open(os.path.join(d, 'marks.json'), 'w'), ensure_ascii=False, indent=0); json.dump(dict(сводка=T, исключённое_а_читатель_счёл_своим=back), open(os.path.join(d, 'readers.json'), 'w'), ensure_ascii=False, indent=0)
        for k, v in T.items(): print(k, v)
