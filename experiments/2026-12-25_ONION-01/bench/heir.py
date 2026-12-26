"""ONION-01, пилот: ошибка стыка унаследована от тела или сделана в самом стыке (план, §10, «Разбор провалов»). Просьбы пишутся руками после чтения провалов: на входах провалившегося случая запускаются исходная программа и та же команда в теле, ответы сравниваются. Денег не стоит.
Просьба: {"прогон": путь записи стыка, "случай": id, "программа": имя, "аргументы": [...], "вход": имя файла случая или null, "файлы": {имя: текст} - если нужны свои вместо файлов случая}
Просьба о готовом теле, без стыка (после данных): {"тело": путь записи тела, "случай": имя, "программа": ..., "аргументы": [...], "вход": ..., "файлы": {...}}
Просьба о программе, написанной с нуля: вместо "тело" - "с нуля": путь записи прогона. "правка": [[файл, было, стало], ...] - проверка причины: код меняется в одном месте и запускается снова.
Просьба о стыке целиком: {"прогон": путь записи стыка, "правка": [...], "все закрытые": true} - команда стыка заново на всех закрытых случаях задания.
Запуск: python3 heir.py ПРОСЬБЫ.json ВЫХОД.json НАБОРЫ"""
import base64, json, lzma, os, sys, tempfile

import box as B, judge as J
from pilot import mod, put


def edit(code, changes):
    """Правка кода перед запуском: каждое «было» должно встретиться ровно один раз."""
    for name, old, new in changes:
        if code[name].count(old) != 1: raise ValueError(f'{name}: «{old[:60]}» встретилось {code[name].count(old)} раз')
        code = {**code, name: code[name].replace(old, new)}
    return code


def one(q, sets, box):
    if q.get('тело'): code, c = json.loads(lzma.open(q['тело']).read())['тело'], {'files': {}}
    elif q.get('с нуля'): code, c = json.loads(lzma.open(q['с нуля']).read())['код'], {'files': {}}
    else: j = json.loads(lzma.open(q['прогон']).read()); code = j['код']; s = J.load_set(f'{sets}/sets/{j["задание"]}.json.xz'); c = [x for k in ('открытые', 'закрытые') for x in s[k] if x['id'] == q['случай']][0]
    files = {k: base64.b64encode(v.encode()).decode() for k, v in q['файлы'].items()} if q.get('файлы') else c['files']
    x = {'id': q['случай'], 'args': q['аргументы'], 'stdin': files[q['вход']] if q.get('вход') else None, 'files': files, 'code': None, 'stdout': ''}; p = q['программа']
    with tempfile.TemporaryDirectory(prefix='onion-') as t:
        os.chmod(t, 0o755); a = J.once(box, 'orig', t, [p], [x], '', 1, 20)[0]; put(f'{t}/body', edit(code, q.get('правка', [])))
        b = J.once(box, 'libs', t, ['python3', f'/work/body/{"" if q.get("с нуля") else "commands/"}{mod(p)}.py'], [{**x, 'code': a['code'], 'stdout': a['out']}], '/work/body', 1, 20)[0]
    say = lambda r: {'код': r['code'], 'вывод': J.text(r['out'], 1500), 'ошибка': r['err'][-500:]}
    return {**q, 'исходная': say(a), 'в теле': say(b), 'тело отвечает как исходная': b['ok']}


def whole(q, sets, box):
    """Уходит ли провал стыка вместе с убранной строкой: сколько закрытых случаев пройдено до правки (по записи) и после неё."""
    j = json.loads(lzma.open(q['прогон']).read()); s = J.load_set(f'{sets}/sets/{j["задание"]}.json.xz')['закрытые']
    with tempfile.TemporaryDirectory(prefix='onion-') as t:
        os.chmod(t, 0o755); put(f'{t}/body', edit(j['код'], q['правка'])); r = J.run(box, 'libs', t, ['python3', f'/work/body/commands/{j["команда"]}.py'], s, '/work/body', 4, 10)
    return {**q, 'задание': j['задание'], 'закрытых': len(s), 'прошло до правки': sum(j['снимки'][-1]['закрытые']), 'прошло после правки': sum(x['ok'] for x in r)}


def main(ask, out, sets):
    box = B.Docker(); res = [(whole if q.get('все закрытые') else one)(q, sets, box) for q in json.load(open(ask))]
    for r in res:
        if r.get('все закрытые'): print(r['прогон'].split('/')[-1], 'с правкой, все закрытые:', r['прошло до правки'], '->', r['прошло после правки'], 'из', r['закрытых'], flush=True); continue
        print((r.get('прогон') or r.get('тело') or r['с нуля']).split('/')[-1], 'с правкой' if r.get('правка') else '', r['случай'], r['программа'], r['аргументы'], 'тело отвечает как исходная:', r['тело отвечает как исходная'], '| код', r['исходная']['код'], r['в теле']['код'], flush=True)
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__': main(*sys.argv[1:4])
