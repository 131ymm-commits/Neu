"""Слово автора о списке отличий: задание с ключом работает, только если в ветке лежит ровно то, что автор утвердил.
Отпечаток берётся от обеих просьб, эталона, восьми наборов и текста списка (§3 плана). План печатает его ещё до ответа автора; после ответа слова автора, число тел и тот же отпечаток записываются в approval.json.
Запуск: python3 approval.py отпечаток | python3 approval.py проверить. Второе печатает число тел на ветвь; код 1 - утверждения нет или после него что-то изменилось."""
import hashlib, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import branches as X      # noqa: E402

HOME = os.path.dirname(HERE); ROOT = os.path.join(HOME, '../..'); PLAN = f'{HOME}/PLAN-BRANCHES.md'; WORD = f'{HOME}/approval.json'
FILES = ('bench/one/_one.py', 'bench/one/Dockerfile'); SETS = [f'gha_out/onion01b_sets/{b}/sets/{p}.json.xz' for b in ('exact', 'rule') for p in ('shyaml', 'cfn-flip', 'remarshal', 'yamale')]


def listed(plan):
    """Текст §3 плана - то, что автор утверждает."""
    m = re.search(r'^## 3\. .*?(?=^## 4\. )', plan, re.M | re.S); assert m, 'в плане нет §3'; return m[0]


def fingerprint(plan):
    h = hashlib.sha256(); parts = [('просьбы', '\n'.join([X.TASK, *(f'{k}: {v}' for k, v in X.RULES.items())]).encode())] + [(f, open(f'{HOME}/{f}', 'rb').read()) for f in FILES] + [(f, open(f'{ROOT}/{f}', 'rb').read()) for f in SETS] + [('§3', listed(plan).encode())]
    for name, data in parts: h.update(f'{name} {hashlib.sha256(data).hexdigest()}\n'.encode())
    return h.hexdigest()[:32]


def check(plan, word):
    """Число тел на ветвь или причина отказа."""
    if not word or not str(word.get('слова', '')).strip(): return 'нет слова автора о списке отличий'
    now = fingerprint(plan)
    if word.get('отпечаток') != now: return f'утверждено {word.get("отпечаток")}, а в ветке {now}'
    if now not in plan: return 'в плане напечатан другой отпечаток'
    return word['тел'] if word.get('тел') in (3, 5) else f'число тел на ветвь: {word.get("тел")}'


def main(what):
    plan = open(PLAN, encoding='utf-8').read()
    if what == 'отпечаток': print(fingerprint(plan)); return
    r = check(plan, json.load(open(WORD, encoding='utf-8')) if os.path.exists(WORD) else None); print(r)
    if not isinstance(r, int): sys.exit(1)


if __name__ == '__main__': main(sys.argv[1])
