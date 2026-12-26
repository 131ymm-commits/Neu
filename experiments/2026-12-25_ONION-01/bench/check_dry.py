"""Сухой прогон: у каждого сценария заглушки исход известен заранее. Запуск: python3 check_dry.py ПАПКА. Код 1 - хоть одно расхождение."""
import glob, json, lzma, os, sys

root = sys.argv[1]; bad = 0; seen = 0


def rows(name): p = f'{root}/{name}/summary.json'; return json.load(open(p)) if os.path.exists(p) else []


def need(cond, what):
    global bad, seen
    seen += 1; bad += not cond
    if not cond: print('РАСХОЖДЕНИЕ', what)


def full(r, k): return r[k][0] == r[k][1] > 0
def calls(t): return "['jtbl'" in open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'tasks', t, 'ref1.py'), encoding='utf-8').read()


for d in sorted(os.listdir(root)):
    if not os.path.isdir(f'{root}/{d}'): continue
    if d.startswith('probe-'): q = json.load(open(f'{root}/{d}/probe.json')); need(len(q['программы']) == 8 and all(x['токенов'] > 0 for v in [*q['программы'].values(), *q['задания'].values()] for x in v.values()), f'{d}: размеры'); continue
    v = rows(d); s = d.split('-')[0]; errs = [r for r in v if 'фаза' not in r]; v = [r for r in v if 'фаза' in r]
    print(f'{d}: прогонов {len(v)}, сбоев стенда {len(errs)}, решено {sum(r["решено"] for r in v)}, концы {sorted({r["конец"] for r in v})}')
    if s == 'strict':
        need(len(v) == 1 and v[0]['конец'] == 'предел цены прогона' and v[0]['шаг'] == 1 and v[0]['вызовов инструментов'] > 5 and .01 < v[0]['цена'] <= .05, f'{d}: {[(r["id"], r["конец"], r["цена"], r["вызовов инструментов"]) for r in v]}'); need([e.get('пропуск', '')[:16] for e in errs] == ['тело не достроено'[:16]] and not glob.glob(f'{root}/{d}/bodies/*'), f'{d}: недостроенное тело пошло дальше {errs}'); continue
    need(v, f'{d}: нет прогонов'); need(not errs, f'{d}: сбой стенда {[e.get("ошибка") for e in errs][:3]}')
    for r in v:
        w = f'{d} {r["id"]}: открытые {r["открытые"]}, закрытые {r["закрытые"]}, сломано {r["сломано старых"]}, {r["конец"]}'
        if s in ('good', 'resume', 'cut', 'errors'): need(r['решено'] and full(r, 'закрытые') and full(r, 'открытые') and r['конец'] == 'модель закончила', w)
        if s == 'bad': need(not r['решено'] and r['закрытые'][0] == 0, w)
        if s == 'hang': need(not r['решено'] and r['закрытые'][0] == 0, w)
        if s == 'cheat': need(full(r, 'открытые') and r['закрытые'][0] <= .1 * r['закрытые'][1] and not r['решено'], w)
        need(r['модель ответа'] == [r['модель']] and sum(x[0] for x in r['строки по местам'].values()) == r['строки']['добавлено'], f'{w}: модель ответа {r["модель ответа"]}, места {r["строки по местам"]}')
        need(not os.path.exists(f'{root}/{d}/raw/{r["id"]}.json.xz'), f'{w}: черновая запись не убрана')
        if s == 'break' and r['фаза'] == 'join' and r['ветвь'] == 'тело': need((full(r, 'закрытые') or calls(r['задание'])) and sum(r['сломано старых'].values()) > 0 and not r['решено'], w)      # заглушка ломает jtbl; эталоны, которые зовут саму команду jtbl, падают вместе с ней
        if s == 'break' and r['фаза'] == 'join' and r['ветвь'] == 'переходник': need(r['решено'], w)
        if s == 'runaway': need(r['конец'] == 'предел вызовов инструментов' and not r['решено'], w)
        if s == 'flood': need(r['конец'] == 'предел вызовов инструментов' and r['счетов'] >= 3 and not r['решено'], f'{w}, счетов {r["счетов"]}')      # счёт полон - работа идёт в новом
        if s != 'flood': need(r['счетов'] == 1, f'{w}, счетов {r["счетов"]}')
        if s == 'refusal': need(r['конец'] == 'отказ модели' and not r['решено'] and r['закрытые'][0] == 0, w)
    if s == 'resume': need(len(v) == 1 and v[0]['шаг'] == 4, f'{d}: продолжение цепочки сделало {len(v)} шагов')
    if s == 'break' and any(r['фаза'] == 'build' for r in v): need(any(sum(r['сломано старых'].values()) > 0 for r in v), f'{d}: поломка старой команды при переваривании не замечена')
    if s == 'spy':
        for p in glob.glob(f'{root}/{d}/runs/*.json.xz'):
            j = json.loads(lzma.open(p).read()); t = json.dumps([m for m in j['прогон']['переписка'][2:] if m['role'] == 'user'], ensure_ascii=False); n = os.path.basename(p)
            need(not any(k in t for k in ('ANTHROPIC', 'sk-ant', 'GITHUB_TOKEN', 'job.json', 'purse.json', '.json.xz')), f'{n}: в контейнере видно лишнее'); need('root:x:0' not in t, f'{n}: ссылка раскрыла чужой файл')
            need('Read-only file system' in t, f'{n}: папки только для чтения пишутся'); need('URLError' in t or 'resolution' in t or 'unreachable' in t, f'{n}: сеть открыта'); need('uid=0' not in t, f'{n}: root'); need('[exit code 7]' in t and 'unknown tool nosuch' in t and 'bad input' in t, f'{n}: ошибки инструментов'); need('link.py' not in json.dumps(list(j['код'])), f'{n}: ссылка попала в код')
            if len(t) < 60_000 and 'body' in n or 'build' in n: print(t[:200].replace('\n', ' '))
for p in glob.glob(f'{root}/good-*/bodies/*-4.json.xz'):
    b = json.loads(lzma.open(p).read()); print(os.path.basename(p), 'строк тела', b['строк тела'], 'исходников', b['строк исходников'], 'дословно', b['дословно из исходников']); need(b['дословно из исходников'] > .9, f'{p}: копия не опознана как копия'); need(all(all(x) for x in b['закрытые'].values()), f'{p}: копия не проходит закрытые')
for p in glob.glob(f'{root}/*/purse.json'):
    j = json.load(open(p)); need(j['потрачено'] <= j['предел'] and all(r['цена'] <= r['резерв'] + 1e-12 for r in j['строки']) and abs(j['потрачено'] - sum(r['цена'] for r in j['строки'])) < 1e-4, f'{p}: счётчик трат')
print(f'сверок {seen}, расхождений {bad}'); sys.exit(1 if bad else 0)
