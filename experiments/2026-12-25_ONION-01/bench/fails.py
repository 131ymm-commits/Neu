"""ONION-01, пилот: провалы вблизи, для разбора руками. Сданный код прогоняется на закрытых случаях, которые он не прошёл; пишется, чего ждали и что вышло. Денег не стоит.
Запуск: python3 fails.py ВЫХОД.json НАБОРЫ ПАПКА [ПАПКА ...]"""
import collections, glob, json, lzma, os, sys, tempfile

import box as B, judge as J, mutants as M
from pilot import SETS, mod, put


def look(j, sets, box, most=12):
    """Промахи одного прогона, не больше трёх на вид и двенадцати всего."""
    n = j.get('задание') or j['программа']; s = J.load_set(f'{sets}/sets/{n}.json.xz')['закрытые']; bad = [c for c, ok in zip(s, j['снимки'][-1]['закрытые']) if not ok]; pick, seen = [], collections.Counter()
    for c in bad:
        if seen[c['kind']] < 3 and len(pick) < most: pick.append(c); seen[c['kind']] += 1
    if not pick: return None
    code, image, env = {'build': ('body', 'libs', '/work/body'), 'scratch': ('program', 'libs', ''), 'join': ('adapter', 'orig', '') if j.get('ветвь') == 'переходник' else ('body', 'libs', '/work/body')}[j['фаза']]
    main = {'program': f'{mod(n)}.py', 'adapter': f'{j.get("команда")}.py', 'body': f'commands/{j["команда"] if "задание" in j else mod(n)}.py'}[code]
    with tempfile.TemporaryDirectory(prefix='onion-') as t:
        os.chmod(t, 0o755); put(f'{t}/{code}', j['код'])
        if code == 'adapter':
            for q in SETS[j['набор']]: put(f'{t}/programs/{q}', M.sources(q))
        res = J.once(box, image, t, ['python3', f'/work/{code}/{main}'], pick, env, 4, 10)
    return {'не прошло': len(bad), 'виды': dict(collections.Counter(c['kind'] for c in bad)), 'случаи': [{'id': c['id'], 'вид': c['kind'], 'вызов': J.show(c, main)[:1800], 'код': [c['code'], r['code']], 'повторился': not r['ok'], 'ждали': J.text(c['stdout'], 1500), 'вышло': J.text(r['out'], 1500), 'ошибка': r['err'][-600:]} for c, r in zip(pick, res)]}


def main(out, sets, dirs):
    box = B.Docker(); res = {}
    for d in dirs:
        for p in sorted(glob.glob(d + '/**/runs/*.json.xz', recursive=True)):
            j = json.loads(lzma.open(p).read()); r = look(j, sets, box)
            if r: res[f"{j['модель']} {j['id']}"] = {'фаза': j['фаза'], 'ветвь': j.get('ветвь'), 'конец': j['конец'], **r}; print(j['id'], r['не прошло'], r['виды'], 'не повторилось', sum(not c['повторился'] for c in r['случаи']), flush=True)
    json.dump(res, open(out, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__': main(sys.argv[1], sys.argv[2], sys.argv[3:])
