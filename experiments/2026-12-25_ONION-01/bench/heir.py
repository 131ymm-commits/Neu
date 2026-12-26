"""ONION-01, пилот: ошибка стыка унаследована от тела или сделана в самом стыке (план, §10, «Разбор провалов»). Просьбы пишутся руками после чтения провалов: на входах провалившегося случая запускаются исходная программа и та же команда в теле, ответы сравниваются. Денег не стоит.
Просьба: {"прогон": путь записи стыка, "случай": id, "программа": имя, "аргументы": [...], "вход": имя файла случая или null, "файлы": {имя: текст} - если нужны свои вместо файлов случая}
Просьба о готовом теле, без стыка (после данных): {"тело": путь записи тела, "случай": имя, "программа": ..., "аргументы": [...], "вход": ..., "файлы": {...}}
Запуск: python3 heir.py ПРОСЬБЫ.json ВЫХОД.json НАБОРЫ"""
import base64, json, lzma, os, sys, tempfile

import box as B, judge as J
from pilot import mod, put


def one(q, sets, box):
    if q.get('тело'): code, c = json.loads(lzma.open(q['тело']).read())['тело'], {'files': {}}
    else: j = json.loads(lzma.open(q['прогон']).read()); code = j['код']; s = J.load_set(f'{sets}/sets/{j["задание"]}.json.xz'); c = [x for k in ('открытые', 'закрытые') for x in s[k] if x['id'] == q['случай']][0]
    files = {k: base64.b64encode(v.encode()).decode() for k, v in q['файлы'].items()} if q.get('файлы') else c['files']
    x = {'id': q['случай'], 'args': q['аргументы'], 'stdin': files[q['вход']] if q.get('вход') else None, 'files': files, 'code': None, 'stdout': ''}; p = q['программа']
    with tempfile.TemporaryDirectory(prefix='onion-') as t:
        os.chmod(t, 0o755); a = J.once(box, 'orig', t, [p], [x], '', 1, 20)[0]; put(f'{t}/body', code)
        b = J.once(box, 'libs', t, ['python3', f'/work/body/commands/{mod(p)}.py'], [{**x, 'code': a['code'], 'stdout': a['out']}], '/work/body', 1, 20)[0]
    say = lambda r: {'код': r['code'], 'вывод': J.text(r['out'], 1500), 'ошибка': r['err'][-500:]}
    return {**q, 'исходная': say(a), 'в теле': say(b), 'тело отвечает как исходная': b['ok']}


def main(ask, out, sets):
    box = B.Docker(); res = [one(q, sets, box) for q in json.load(open(ask))]
    for r in res: print((r.get('прогон') or r['тело']).split('/')[-1], r['случай'], r['программа'], r['аргументы'], 'тело отвечает как исходная:', r['тело отвечает как исходная'], '| код', r['исходная']['код'], r['в теле']['код'], flush=True)
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__': main(*sys.argv[1:4])
