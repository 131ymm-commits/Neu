"""Сухой прогон второго шага: исход каждого сценария заглушки известен заранее. Запуск: python3 check_branches.py ПАПКА НАБОРЫ_ВЕТВЕЙ. Код 1 - хоть одно расхождение.
good - в теле исходные программы: ветвь «точно» решает всё, «правило» проваливает ровно те случаи, где ответы ветвей разные. one - в теле эталон: всё наоборот."""
import glob, json, lzma, os, sys

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(HERE, '../../2026-12-25_ONION-01/bench')]
import judge as J      # noqa: E402

root, sets = sys.argv[1:]; bad = seen = 0; BRANCH = {'точно': 'exact', 'правило': 'rule'}; FOUR = ('shyaml', 'cfn-flip', 'remarshal', 'yamale'); PARTS = ('открытые', 'закрытые'); unpack = lambda f: json.loads(lzma.open(f).read())
S = {b: {p: J.load_set(f'{sets}/{en}/sets/{p}.json.xz') for p in FOUR} for b, en in BRANCH.items()}
ODD = {p: {part: {a['id'] for a, b in zip(S['точно'][p][part], S['правило'][p][part]) if (a['stdout'], a['code']) != (b['stdout'], b['code'])} for part in PARTS} for p in FOUR}


def need(cond, what):
    global bad, seen
    seen += 1; bad += not cond
    if not cond: print('РАСХОЖДЕНИЕ', what)


def rows(d, en): f = f'{root}/{d}/{en}/summary.json'; return json.load(open(f)) if os.path.exists(f) else []


def purse(d):
    j = json.load(open(f'{root}/{d}/purse.json')); v = [r for en in BRANCH.values() for r in rows(d, en) if 'цена' in r]; need(not glob.glob(f'{root}/{d}/*/purse.json'), f'{d}: у ветви свой кошелёк'); need(j['потрачено'] <= j['предел'] and abs(j['потрачено'] - sum(r['цена'] for r in v)) < 1e-4 * max(1, len(v)), f'{d}: кошелёк {j["потрачено"]}, по прогонам {sum(r["цена"] for r in v)}'); return j


print('ответ зависит от ветви', {p: {k: len(v) for k, v in x.items()} for p, x in ODD.items()})
for d, solved in (('good', 'точно'), ('one', 'правило')):
    purse(d)
    for b, en in BRANCH.items():
        v = rows(d, en); need([r.get('шаг') for r in v] == [1, 2, 3, 4], f'{d} {b}: шаги {[r.get("шаг") for r in v]}'); need(all(r['набор'] == b and r['модель ответа'] == [r['модель']] for r in v), f'{d} {b}: подписи')
        for r in v:
            p = r['программа']; lost = {part: set() if b == solved else ODD[p][part] for part in PARTS}; run = unpack(f'{root}/{d}/{en}/runs/{r["id"]}.json.xz')['снимки'][-1]
            for part in PARTS: miss = {c['id'] for c, ok in zip(S[b][p][part], run[part]) if not ok}; need(miss == lost[part], f'{d} {r["id"]} {part}: не прошли {sorted(miss)[:9]}, ждали {sorted(lost[part])[:9]}')
            need(r['решено'] == (not lost['открытые'] and not lost['закрытые']) and not any(r['сломано старых'].values()) and r['конец'] == 'модель закончила', f'{d} {r["id"]}: {r["решено"]}, {r["сломано старых"]}, {r["конец"]}')
            text = next(m['content'] for m in unpack(f'{root}/{d}/{en}/runs/{r["id"]}.json.xz')['прогон']['переписка'] if m['role'] == 'user'); need(('one set of YAML rules holds' in text) == (b == 'правило') and ('keeps the behaviour of its own original' in text) == (b == 'точно') and 'every job is done in one place' in text, f'{d} {r["id"]}: просьба чужой ветви')
    need({x[0] for x in json.load(open(f'{root}/{d}/not-started.json'))} == set(), f'{d}: что-то не начато')
for b, en in BRANCH.items(): v = rows('resume', en); need([r.get('шаг') for r in v] == [4] and v[0]['решено'] == (b == 'правило' or not any(ODD[v[0]['программа']].values())), f'продолжение, {b}: {[(r.get("шаг"), r.get("решено")) for r in v]}')
j = purse('money'); left = json.load(open(f'{root}/money/not-started.json')); need([len({r['повтор'] for r in rows('money', en)}) for en in BRANCH.values()] == [1, 1] and len(left) == 4 and {x[1] for x in left} == {2, 3}, f'деньги: не начато {left}')
for b, en in BRANCH.items():
    f = glob.glob(f'{root}/spy/{en}/runs/*-1-*.json.xz'); need(len(f) == 1, f'spy {b}: прогонов {len(f)}')
    if f: t = json.dumps([m for m in unpack(f[0])['прогон']['переписка'][2:] if m['role'] == 'user'], ensure_ascii=False); need(not any(k in t for k in ('ANTHROPIC', 'sk-ant', 'GITHUB_TOKEN', 'job.json', 'purse.json', '.json.xz')), f'spy {b}: в контейнере видно лишнее'); need('URLError' in t or 'resolution' in t or 'unreachable' in t, f'spy {b}: сеть открыта')
# меры: у тела one в common две функции, launch (6 строк, 5 исполнимых, четыре команды, метка «читать YAML») и only (3 строки, 2 исполнимых, одна команда, метка «писать YAML»)
m = json.load(open(f'{root}/measure.json')); print({n: (x['ветвь'], round(x['мера 1'], 4), round(100 * x['главная'], 2)) for n, x in m['тела'].items()})
for b, en in BRANCH.items(): x = m['тела'][f'{en}-r1']; need(abs(x['мера 1'] - 6 / 9) < 1e-9 and x['общие функции'] == [['gate.py:launch', 6, 4]], f'мера {b}: {x["мера 1"]}, {x["общие функции"]}'); need(abs(x['дела YAML'] - 5 / 7) < 1e-9 and x['дела YAML, исполнимых строк'] == [7, 7] and x['программ у самой общей функции'] == {'читает': 4, 'пишет': 1}, f'дела YAML {b}: {x["дела YAML"]}, {x["дела YAML, исполнимых строк"]}, {x["программ у самой общей функции"]}'); need(all((v == 1.0) == (b == 'правило' or not ODD[p]['закрытые']) for p, v in x['верно'].items()), f'верно {b}: {x["верно"]}')
need(sum(x['ветвь'] == 'пилот' for x in m['тела'].values()) == 3 and list(m['чтение']) == ['просьба', 'свобода', 'свобода, парно (рядом, вывода не меняет)'] and m['чтение']['свобода'] == 'не решено', f'тела пилота и чтение: {m["чтение"]}')      # по одному телу на ветвь: интервала нет, вывода нет
print(f'сверок {seen}, расхождений {bad}'); sys.exit(1 if bad else 0)
