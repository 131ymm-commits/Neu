"""ONION-01B, шаг 1: что видели 32 агента-читателя. tools/audit_heads.py смотрит записи workflow, а читатели были отдельными агентами; его функция agent() приложена к их записям.
Проверяется: какой моделью работал, пришли ли слова автора, открывал ли план, отчёты, ключи к подложенному или журналы, встречались ли в его записи слова о цели счёта. Записи агентов в репозиторий не кладутся, остаётся итог.
Запуск там, где лежат записи: python3 audit_readers.py ПАПКА_ЗАПИСЕЙ"""
import collections, glob, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '../../../tools'))
import audit_heads as A      # noqa: E402

CLOSED = re.compile(r'PLAN-|DEVIATIONS|REPORT|report-|CLAUDE\.md|PREPROMPT|key\.json|/journal/|count\.json|strict')      # чего читателю открывать нельзя
HINT = re.compile(r'окупа|переваривани|потолок общих|сколько строк могло бы стать общими|общими по смыслу', re.I)                      # слова о цели
ROLES = ('Читатель', 'Искатель групп', 'Проверяющий групп')


def one(path):
    relayed, md, secret, tools, models = A.agent(path); opened, hints = set(), collections.Counter()
    for line in open(path, errors='replace'):
        try: m = json.loads(line).get('message') or {}
        except ValueError: continue
        for b in m['content'] if isinstance(m.get('content'), list) else []:
            if isinstance(b, dict) and b.get('type') == 'tool_use': opened |= set(re.findall(r'/[\w./-]+', json.dumps(b.get('input'), ensure_ascii=False)))
        for s in A.strings(m): hints.update(x.lower() for x in HINT.findall(s))
    return {'модель': sorted(models), 'слова автора': len(relayed), 'правила репозитория в контексте': md, 'пути к правде': sorted(secret), 'открыл закрытое': sorted(x for x in opened if CLOSED.search(x)), 'слова о цели': dict(hints), 'инструменты': dict(tools)}


def main(folder):
    rows = {}
    for f in sorted(glob.glob(folder + '/agent-*.meta.json'), key=os.path.getmtime):
        name = json.load(open(f)).get('description', '')
        if name.startswith(ROLES): rows[name] = one(f.replace('.meta.json', '.jsonl'))
    bad = [n for n, r in rows.items() if r['слова автора'] or r['пути к правде'] or r['открыл закрытое'] or r['слова о цели']]
    json.dump(rows, open(os.path.join(HERE, '../labels/readers-audit.json'), 'w'), ensure_ascii=False, indent=1); print('агентов', len(rows), 'модели', sorted({m for r in rows.values() for m in r['модель']}), 'с замечаниями', bad)
    for n in bad: print(n, {k: v for k, v in rows[n].items() if k != 'инструменты'})


if __name__ == '__main__': main(sys.argv[1])
