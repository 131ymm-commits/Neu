"""Таблицы §9 плана: что известно о проверках до трат. Берёт report.json и сами наборы, mutants.json заданий раннера. Запуск: python3 ready.py ПАПКА_НАБОРОВ ПАПКА_МУТАНТОВ [ещё]"""
import base64, collections, json, lzma, sys

R = json.load(open(sys.argv[1] + '/report.json')); M = {}
for d in sys.argv[2:]: M.update(json.load(open(d + '/mutants.json')))
prog = [k for k, v in R.items() if v['род'] == 'программа']; task = [k for k, v in R.items() if v['род'] == 'стык']; f = lambda x: f'{x:.2f}'.replace('.', ',')
bad = [k for k, v in R.items() if 'ошибка' in v]
if bad: print('ОШИБКИ', bad)


def floor(k):
    """Пол: доля закрытых случаев, которую проходит команда без работы. Берётся лучшая из четырёх: молчит; повторяет вход; всегда даёт самый частый ответ открытых; для yamale - соглашается со всем."""
    s = json.loads(lzma.open(f'{sys.argv[1]}/sets/{k}.json.xz').read()); h = s['закрытые']; b = lambda x: base64.b64decode(x or ''); top = collections.Counter((c['stdout'], c['code']) for c in s['открытые']).most_common(1)[0][0]
    got = {'молчит': sum(not c['stdout'] and c['code'] == 0 for c in h), 'повторяет вход': sum(c['code'] == 0 and b(c['stdout']) in [b(c['stdin']), *map(b, c['files'].values())] and bool(c['stdout']) for c in h), 'один ответ': sum((c['stdout'], c['code']) == top for c in h)}
    if k == 'yamale': got['соглашается'] = sum(c['code'] == 0 for c in h)      # сверху: успех печатается одинаково, но с именем файла
    w = max(got, key=got.get); return f"{f(got[w] / len(h))} ({w})"


def mut(k):
    if k not in M or 'итог' not in M[k]: return '— | — | —'
    t = M[k]['итог']; return f"{t['ловит хоть кто-то']} из {t['мутантов']} | {t['открытые']} | {t['закрытые']}"


print('| программа | случаев годных | открытых / закрытых | покрытие строк | пол: доля закрытых у пустой команды | мутантов ловит хоть кто-то | из них открытые | закрытые |\n|---|---|---|---|---|---|---|---|')
for k in prog:
    v = R[k]; c = v['покрытие']; print(f"| {k} | {v['годных']} | {v['открытых']} / {v['закрытых']} | {f(sum(x['пройдено'] for x in c.values()) / sum(x['строк'] for x in c.values()))} | {floor(k)} | {mut(k)} |")
if task:
    print('\n| задание | случаев годных | открытых / закрытых | второй эталон сошёлся | наивный стык | мутантов эталона ловит хоть кто-то | из них открытые | закрытые |\n|---|---|---|---|---|---|---|---|')
    for k in task:
        v = R[k]; q = lambda n: f"{v[n]['сошлось']} из {v[n]['из']}" if n in v else '—'; print(f"| {k} | {v['годных']} | {v['открытых']} / {v['закрытых']} | {q('ref2.py')} | {q('pipe.sh')} | {mut(k)} |")
drop = {k: v['выброшено'] for k, v in R.items() if v.get('выброшено')}; print('\nвыброшено:', json.dumps(drop, ensure_ascii=False)); print('копия не прошла:', {k: len(v['копия']) for k, v in M.items() if v.get('копия')})
