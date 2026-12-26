"""ONION-01B, шаг 2: числа плана - из файлов бесплатных заданий в шаблон plan-branches.tmpl.md. Запуск: python3 make_plan.py. Имя ⟦...⟧ без значения - ошибка."""
import glob, json, lzma, os, re, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__)); HOME = os.path.dirname(HERE); G = os.path.join(HERE, '../../../gha_out'); sys.path.insert(0, HERE)
import approval as A, branch_sets as S, branches as X, texts as T     # noqa: E402

load = lambda f: json.load(open(f)); ru = lambda x, d=1: f'{x:.{d}f}'.replace('.', ','); pc = lambda x, d=0: ru(100 * x, d); FOUR = S.FOUR; low = lambda v: v[0].lower() + v[1:]


def examples():
    """Примеры и оговорки списка: каждая сверена с настоящим запуском исходной программы и эталона (probe_list.py, сухой прогон)."""
    j = load(f'{G}/onion01b_dry/probe.json'); a, b = (lambda k: j[k]['было']['вывод']), (lambda k: j[k]['стало']['вывод']); no = lambda k, w: j[k][w]['код'] != 0; same = lambda k: (a(k), j[k]['было']['код']) == (b(k), j[k]['стало']['код']); data = lambda t: json.loads(t)
    facts = {
     '1: буквы': a('буквы').startswith('a: "\\u0434\\u0430"\n') and b('буквы').startswith('a: да\n'),
     '2: переносы': a('переносы').startswith("a: 'one\n\n  two\n\n  '\n") and b('переносы').startswith('a: "one\\ntwo\\n"\n') and a('переносы, без ключа -y').startswith("a: 'one\n") and b('переносы, без ключа -y').startswith('a: "one\\ntwo\\n"'),
     '3: одно значение': (a('одно значение'), b('одно значение')) == ('x\n', 'x\n...\n') and same('одно значение, без ключа -y') and (a('ключи'), b('ключи')) == ('a\n\nb\n\n', 'a\n...\n\nb\n...\n\n') and same('ключи, без ключа -y') and b('значения').count('\n...\n') == 2 and '...' not in a('значения'),
     '3: слово под меткой': a('слово под меткой').startswith('a: !secret pw\n') and b('слово под меткой').startswith("a: !secret 'pw'\n"),
     '4: список': a('список') == 'b:\n  - 1\n  - 2\n' and b('список') == 'b:\n- 1\n- 2\n',
     '5: общий блок': no('общий блок', 'было') and not no('общий блок', 'стало') and data(b('общий блок')) == {'a': {'k': 1}, 'b': {'k': 1}},
     '6: слова': '- yes\n' in a('слова') and '- on\n' in a('слова') and "- 'yes'\n- 'on'\n- '010'\n- '1:30'\n- no way\n" == b('слова'),
     '6: число под меткой': (a('число под меткой'), b('число под меткой')) == ('a: !x 5\n', "a: !x '5'\n"),
     '6: отступ': '-   1\n' in a('отступ') and '- 1\n' in b('отступ') and '-   b: 2\n    c: 3\n' in a('отступ') and '-   b: 2\n    c: 3\n' in b('отступ'),
     '6: длинный текст': a('длинный текст') != b('длинный текст') and a('длинный текст').split() == b('длинный текст').split(),
     '6: одно слово': a('одно слово').strip() == 'x' and '...' not in a('одно слово') and b('одно слово') == 'x\n...\n',
     '7: да, числа, время': data(a('да, числа, время')) == {'a': 'on', 'b': 10, 'c': '1:30', 'd': 1000.0, 'e': 15, 'f': 888} and data(b('да, числа, время')) == {'a': True, 'b': 8, 'c': 90, 'd': '1e3', 'e': '0o17', 'f': '0888'},
     '7: пометка 1.2': (data(a('пометка 1.2 в самом файле')), data(b('пометка 1.2 в самом файле'))) == ({'a': 'yes'}, {'a': True}),
     '7: ключи yes и true': a('ключи yes и true').count(':') == 2 and b('ключи yes и true') == 'true: 2\n',
     '7: ключ on': data(a('ключ on')) == {'on': 'push'} and no('ключ on', 'стало'),
     '8: повтор ключа': no('повтор ключа', 'было') and data(b('повтор ключа')) == {'a': 2},
     'yaml-1.2: чтение прежнее': same('читает yaml-1.2') and same('повтор ключа, yaml-1.2') and no('повтор ключа, yaml-1.2', 'стало'), 'yaml-1.2: запись новая': (a('пишет yaml-1.2').strip(), b('пишет yaml-1.2').strip()) == ('- yes', "- 'yes'") or ("- yes\n" in a('пишет yaml-1.2') and "- 'yes'\n" in b('пишет yaml-1.2')),
     '9: метка': 'Validation success' not in a('метка') and no('метка', 'было') and not no('метка', 'стало'),
     '9: метка у числа': no('метка у числа', 'было') and no('метка у числа', 'стало') and 'is not a int' in b('метка у числа'),
     '-p ruamel прежний': same('метка, -p ruamel')}
    lost = [k for k, ok in facts.items() if not ok]; assert not lost, ('список обещает не то, что показал запуск', lost); return len(j)


ROW = {  # к какой строке списка относится каждое различие проб чтения, записи и команд (probe_rules.py)
 'shyaml': {1: 'не ASCII', 2: 'строки', 3: 'слово, число, ничего, метка наружу, своя метка у слова'},
 'cfn-flip': {4: 'вложенность, повторный кусок, ссылка наружу, ссылка на себя', 5: 'слияние, слияние списком, слияние без анкера, слияние после ключа', 10: 'JSON с табуляцией'},
 'remarshal': {6: 'слова, длинная строка, слово, число, ничего, метка наружу, своя метка у слова, пустой вход, только примечание', 7: 'да и нет, восьмеричное 1.1, восьмеричное 1.2, шестидесятеричное, дробные, ключ да, указание 1.2',
               8: 'повтор ключа, повтор ключа внутри, JSON с повтором, ключи наружу', 10: 'числа, множество наружу, упорядоченный словарь, ключ список'},
 'yamale': {9: 'своя метка у слова, своя метка у списка, своя метка у словаря, метка Ref, полная метка, метка через ручку, метка Python', 10: 'знак равенства'}}


def whole():
    """Полнота списка: исходные программы и эталон сравнены на одних и тех же пробах, и каждое различие отнесено к строке. Возвращает: проб, различий, отказов с другими словами."""
    a, b = load(f'{G}/onion01b_rules/rules.json'), load(f'{G}/onion01b_sets/rules.json'); told = {(p, k) for p, v in ROW.items() for ks in v.values() for k in ks.split(', ')}; seen, words = set(), 0; no = lambda x: x.startswith('ОТКАЗ') if isinstance(x, str) else x['код'] != 0
    show = lambda x: x if isinstance(x, str) else (x['код'], x['вывод'])
    assert {q: list(v) for q, v in a.items()} == {q: list(v) for q, v in b.items()}
    for part, v in a.items():
        for k, by in v.items():
            for who, x in by.items():
                y = b[part][k][who]
                if who == 'вход': assert x == y; continue
                if who == 'yamale -p ruamel': continue      # проба читала всеми программами в одном процессе, и remarshal менял там чужую библиотеку; сама команда с этим ключом сверена отдельно (examples, «-p ruamel прежний»)
                if no(x) and no(y): words += x != y if isinstance(x, str) else re.sub(r'/tmp/\w+', '', x['ошибка']) != re.sub(r'/tmp/\w+', '', y['ошибка']); assert isinstance(x, str) or show(x) == show(y); continue
                if show(x) != show(y): seen.add((who.split(' ')[0], k))
    assert seen == told, ('список неполон или в нём лишнее', seen ^ told); w, n = a['запись YAML'], b['запись YAML']; line = lambda v, k: next(x for x in v['remarshal']['вывод'].split('\n') if x.startswith(k + ': '))
    assert (line(w['слова'], 's'), line(n['слова'], 's'), line(w['числа'], 'c'), line(n['числа'], 'c')) == ("s: '0o10'", 's: 0o10', 'c: 1e+100', 'c: 1.0e+100') and w['ключи наружу']['remarshal']['код'] == 1 and n['ключи наружу']['remarshal']['вывод'] == '1: b\nnull: c\n' and b['чтение']['метка Python']['yamale'] == '{"a": [int 1, int 2]}'
    return sum(len(v) for v in a.values()), len(seen), words


def otherwise():
    """Ответы строки 6, которые прежний читатель поймёт иначе. Два читателя: YAML 1.1 (PyYAML) и YAML 1.2 (те же слова, числа и «да/нет» по его основной схеме). Возвращает: сколько ответов сверено, что иначе у 1.1, что иначе у 1.2."""
    import base64, yaml
    core = 'tag:yaml.org,2002:'
    def own(loader): loader.add_constructor(None, lambda l, n: (n.tag, n.value if isinstance(n, yaml.ScalarNode) else [l.construct_object(x, deep=True) for x in n.value] if isinstance(n, yaml.SequenceNode) else [(l.construct_object(k, deep=True), l.construct_object(x, deep=True)) for k, x in n.value])); return loader
    class Old(yaml.SafeLoader): pass
    class New(yaml.SafeLoader): yaml_implicit_resolvers = {}
    for tag, rx, first in (('null', r'(?:~|null|Null|NULL|)$', ['~', 'n', 'N', '']), ('bool', r'(?:true|True|TRUE|false|False|FALSE)$', list('tTfF')), ('int', r'(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)$', list('-+0123456789')),
                           ('float', r'(?:[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))$', list('-+0123456789.'))): New.add_implicit_resolver(core + tag, re.compile(rx), first)
    New.add_constructor(core + 'int', lambda l, n: (lambda s: int(s[2:], 8) if s[:2] == '0o' else int(s[2:], 16) if s[:2] == '0x' else int(s))(l.construct_scalar(n))); New.add_constructor(core + 'float', lambda l, n: float(l.construct_scalar(n).lower().replace('.inf', 'inf').replace('.nan', 'nan')))
    own(Old); own(New); mean = lambda t, loader: repr(list(yaml.load_all(t, Loader=loader))); known = '[0o10, 010, 1e3, 1:30, yes, 0x1F, .inf, ~, true, "0o10"]'
    assert (mean(known, Old), mean(known, New)) == ("[['0o10', 8, '1e3', 90, True, 31, inf, None, True, '0o10']]", "[[8, 10, 1000.0, '1:30', 'yes', 31, inf, None, True, '0o10']]")
    text = lambda x: base64.b64decode(x).decode(); mine = [x for x in json.loads(lzma.open(f'{G}/onion01b_sets/one-new.json.xz').read())['remarshal']['ответы'] if x['часть'] != 'запас' and x['правила'] == ['write']]; assert not any(x['код был'] or x['код стал'] for x in mine)
    return len(mine), *([x['id'] for x in mine if mean(text(x['было']), q) != mean(text(x['стало']), q)] for q in (Old, New))


def rows():
    """Список отличий. Числа - сколько ответов меняет одно правило на всех входах программы (one_read.py по файлу onion01b_sets/one-new.json.xz)."""
    n = load(f'{HOME}/labels/read-one-new.json'); by = lambda p, r: n[p]['по правилам']['только ' + r]; how = lambda p, r, k: n[p]['правило и как'].get(f'{r} / {k}', 0); of = {p: n[p]['случаев'] for p in FOUR}
    refuse, back, sense = (how('remarshal', 'read', k) for k in ('отказ стал ответом', 'ответ стал отказом', 'смысл')); assert refuse + back + sense == by('remarshal', 'read') and by('cfn-flip', 'tabs') == 0
    for p in FOUR: assert n[p]['по правилам']['нет правил'] == 0 and n[p]['по правилам']['все'] == n[p]['изменилось'] == n[p]['по правилам']['все, второй раз'], p
    v = [('shyaml', 'буквы любых алфавитов печатаются буквами, как у cfn-flip и remarshal', r'`"\u0434\u0430"` → `да`', by('shyaml', 'letters'), 'вид'),
         ('shyaml', 'текст с переносами строк — в двойных кавычках, как у cfn-flip и remarshal; сейчас в одинарных', r'''`'one⏎⏎  two⏎⏎  '` → `"one\ntwo\n"`''', by('shyaml', 'breaks'), 'вид'),
         ('shyaml', 'с ключом `-y` после каждого одиночного значения идёт строка `...`; слово под меткой — в кавычках', "`x` → `x⏎...`, `!secret pw` → `!secret 'pw'`", by('shyaml', 'python'), 'вид; строк больше'),
         ('cfn-flip', 'пункты списка печатаются без отступа, как у shyaml и remarshal', '`b:⏎  - 1` → `b:⏎- 1`', by('cfn-flip', 'lists'), 'вид'),
         ('cfn-flip', 'запись `<<:` (вставить общий блок) раскрывается, как у остальных трёх', 'отказ → ответ', by('cfn-flip', 'merge'), 'ответ вместо отказа'),
         ('remarshal', 'слова, похожие на «да», число или время, — в кавычках, как у shyaml и cfn-flip; слово и число под меткой — тоже; длинный текст переносится на новую строку в другом месте; после одиночного значения — `...`', "`- yes` → `- 'yes'`, `!x 5` → `!x '5'`", by('remarshal', 'write'), 'вид'),
         ('remarshal', 'читает YAML по правилам версии 1.1, как остальные три', '`on` → «да», `010` → 8, `1:30` → 90', back + sense, '**смысл**'),
         ('remarshal', 'если ключ повторён, остаётся последний, как у остальных трёх', 'отказ → ответ', refuse, 'ответ вместо отказа'),
         ('yamale', 'незнакомая метка (`!secret pw`) больше не роняет проверку: значение проверяется без неё; остальные три программы такие метки принимают', 'падение → ответ', by('yamale', 'tags'), 'ответ вместо падения')]
    out = ['| № | кто меняется | что станет другим | было → станет | ответов | что меняется |', '|---|---|---|---|---|---|'] + [f'| {i} | {p} | {a} | {b} | {k} из {of[p]} | {c} |' for i, (p, a, b, k, c) in enumerate(v, 1)]
    out.append(f'| {len(v) + 1} | разные | мелочи, до которых не дошёл ни один вход: cfn-flip принимает табуляцию внутри JSON; remarshal отказывается от списка в роли ключа, `!!omap` читает списком пар, множество печатает по порядку, `1e+100` пишет как `1.0e+100`, а слово `0o10` — без кавычек; yamale принимает знак `=` как слово | — | 0 | — |')
    return '\n'.join(out), ', '.join(f'у {p} {n[p]["изменилось"]} из {of[p]}' for p in FOUR), of


def power(j):
    """Доля испытаний, где правило чтения увидело бы прирост (нижний край выше нуля), - по таблице на сравнение."""
    out = {}
    for what, v in j['мощность'].items():
        sds = list(dict.fromkeys(x['разброс'] for x in v)); pairs = list(dict.fromkeys(tuple(x['тел']) for x in v)); at = {(tuple(x['тел']), x['разброс'], x['прирост']): x['слова'] for x in v}; assert len(at) == len(v) == len(sds) * len(pairs) * len({x['прирост'] for x in v})
        head = '| настоящий прирост, пунктов | ' + ' | '.join(f'разброс {ru(sd)}: {a} и {b}' for sd in sds for a, b in pairs) + ' |'; body = [f'| {e} | ' + ' | '.join(f'{pc(at[q, sd, e].get("выше нуля", 0))} %' for sd in sds for q in pairs) + ' |' for e in dict.fromkeys(x['прирост'] for x in v)]
        out[what] = ('\n'.join([head, '|---|' + '---|' * (len(sds) * len(pairs)), *body]), sds, pairs, at)
    return out


def shift(seen):
    """Насколько выросла бы главная мера у тел пилота без всякого слияния, если бы читатели отнесли к разбору ключей все функции файлов команд."""
    import branch_measure as M
    tr = M.unpack(seen); up = []
    for n, (_, _, files) in M.pilot().items():
        lab = [load(f'{HOME}/labels/functions/{q}/{n}.json') for q in 'AB']; mine = {x['id'] for x in T.functions(M.py(files)) if x['файл'].startswith('commands/')}; up.append(100 * (M.body(files, tr[n], [{**l, **{i: 'args' for i in mine}} for l in lab])['главная'] - M.body(files, tr[n], lab)['главная']))
    return st.mean(up), max(up)


def checks():
    d = f'{G}/onion01b_dry'; r = load(f'{G}/onion01b_sets/sets-report.json'); m, m2 = (load(f'{G}/{x}/mutants.json') for x in ('onion01b_mut', 'onion01b_mutr')); old = {}
    for i in range(1, 6): old |= load(f'{G}/onion01_mut{i}/mutants.json')
    log = open(f'{d}/log.txt', encoding='utf-8').read(); ok = re.search(r'сверок (\d+), расхождений 0\b', log); assert ok, 'сухой прогон с расхождениями'; assert 'испорченная правда остановила стенд, как и должна' in log
    loader = load(f'{d}/loader.json'); total = sum(r[p][x]['случаев'] for p in FOUR for x in ('открытые', 'закрытые')); assert not any(r[p]['ответ первой ветви не тот, что в пилоте'] or any(r[p]['выпали'].values()) for p in FOUR)
    probes, found, words = whole(); kill = lambda j, p, x='закрытые': j[p]['итог'][x]; assert all(q[p]['итог']['копия не прошла'] == 0 for q in (m, m2) for p in FOUR)
    return f'''- *Наборы.* Все {total} случая дали в обеих ветвях один и тот же ответ при двух прогонах; у исходных программ ответы на случаях пилота те же, что были. Не выпал ни один.
- *Эталон* (`bench/one/_one.py`). С выключенными правилами он отвечает ровно как исходные программы; каждый изменившийся ответ объясняется названным правилом.
- *Хватает ли слов просьбы.* Каждая фраза о YAML в обеих просьбах сверена с поведением программ или с их исходниками (`bench/test_branches.py`). {loader_words(loader)}
- *Список отличий.* Примеры и оговорки §3 — из {examples()} настоящих запусков исходных программ и эталона на одном входе (`bench/probe_list.py`). Полнота: проб чтения, записи и команд — {probes}, различий между исходными программами и эталоном в них — {found}, и каждое отнесено к строке списка (`whole()` в `bench/make_plan.py`). Отказов, где изменились одни слова ошибки, — {words}.
- *Сухой прогон на заглушках*, без платных вызовов: {ok[1]} сверок с заранее известным исходом, расхождений нет. Если в теле лежат исходные программы, ветвь «точно» решает всё, а «правило» проваливает ровно те случаи, где ответы ветвей разные; если лежит эталон — наоборот. Проверены продолжение после обрыва, остановка по деньгам, закрытая сеть; ключа и файлов стенда из контейнера не видно. На заглушке с известной долей общих строк меры дали её точно. Это третий прогон: первый дал 27 расхождений, второй упал (логи — коммиты `304847a6` и `90959eae`). Ошибки были в заглушке и в самой проверке, а не в стенде ветвей.
- *Испорченная правда.* В закрытых ответах испорчен один: стенд отказался до первого вызова.
- *Мутанты.* Из 40 испорченных копий каждой программы закрытые случаи ловят у ветви «точно»: ''' + ', '.join(f'{p} {kill(m, p)} (в пилоте {kill(old, p)})' for p in FOUR) + '. У ветви «правило»: ' + ', '.join(f'{p} {kill(m2, p)}' for p in FOUR) + '.'


def loader_words(j):
    """Правила в просьбе описаны через PyYAML на Python, эталон читает той же библиотекой на C: где ответы разные, модель вывести ответ из просьбы не может."""
    r = load(f'{G}/onion01b_sets/sets-report.json'); total = sum(r[p][x]['случаев'] for p in FOUR for x in ('открытые', 'закрытые')); bad = {k[5:]: [x['id'] for x in v] for k, v in j.items() if k.startswith('rule ') and v}; n = sum(map(len, bad.values()))
    return f'Если читать буквально по этим словам, без библиотеки на C, ответы те же на {total - n} входах из {total}' + ('.' if not n else ': ' + '; '.join(f'у {p} расходятся {len(v)} (№ {", ".join(v)})' for p, v in bad.items()) + '.')


def values():
    p = load(f'{G}/onion01b_dry/power.json'); r = load(f'{G}/onion01b_sets/sets-report.json'); c = load(f'{HOME}/labels/count.json'); b = [x for x in load(f'{G}/onion01_build/build/summary.json') if x['набор'] == 'yaml' and 'цена' in x]; assert len(b) == 12 and p['испытаний'] == 40_000 and p['пороги'] == {'просьба': 8.0, 'свобода': 30.0}
    price = [x['цена'] for x in b]; step = st.mean(price); M = p['меры']; top = p['главная, если слить все общие дела']; only = p['слить только YAML: прирост главной']; span = lambda v, d=0: '–'.join(dict.fromkeys(ru(x, d) for x in sorted(v))); body = {int(n[-1]): x for n, x in p['пилот'].items()}; assert sorted(body) == [1, 2, 3]
    V = {'now': ru(M['главная']['среднее']), 'sd': ru(M['главная']['разброс']), 'top': span(top), 'ynow': ru(M['дела YAML']['среднее']), 'ysd': ru(M['дела YAML']['разброс']), 'yaml': span([only['от'], only['до']], 1), 'yamlmean': ru(only['среднее']), 'way8': pc(8 / (st.mean(top) - M['главная']['среднее'])), 'way30': pc(30 / (100 - M['дела YAML']['среднее'])), 'trials': f'{p["испытаний"]:,}'.replace(',', ' ')}
    for i, x in body.items(): V |= {f'p{i}': pc(x['главная'], 1), f'y{i}': pc(x['дела YAML'], 1), f'w{i}': pc(x['всё тело, по строкам'], 1), f'r{i}': x['программ у самой общей функции']['читает'], f'o{i}': x['программ у самой общей функции']['пишет']}
    a, z = shift(f'{G}/onion01b_dry/seen.json.xz'); V['shift'], V['shiftmax'] = ru(a), ru(z); V['shared'] = r['shyaml']['открытые']['из них общих'] + r['shyaml']['закрытые']['из них общих']; V['gone'] = sum(map(len, S.BEYOND.values()))
    for k, part in (('open', 'открытые'), ('closed', 'закрытые')): v = [r[q][part]['случаев'] for q in FOUR]; V[k + 'min'], V[k + 'max'] = min(v), max(v)
    mine, nine, other = otherwise(); assert not other; V['mine'], V['nine'] = mine, len(nine); V['rules'], V['changed'], _ = rows()
    w = power(p); see = lambda what, q, e, k='выше нуля': [w[what][3][q, sd, e].get(k, 0) for sd in w[what][1]]; three = lambda v: ' / '.join(pc(x) for x in v); V['ask'], V['free'] = w['просьба'][0], w['свобода'][0]
    V |= {'ask3': three(see('просьба', (3, 3), 8)), 'ask5': three(see('просьба', (3, 5), 8)), 'free3': three(see('свобода', (3, 3), 30)), 'free5': three(see('свобода', (5, 5), 30))}; half = [x for what, e, qs in (('просьба', 8, ((3, 3), (3, 5))), ('свобода', 30, ((3, 3), (5, 5)))) for q in qs for x in see(what, q, e, 'крупный прирост')]; V['halflow'], V['halfhigh'] = pc(min(half)), pc(max(half))
    false = [x for what, qs in (('просьба', ((3, 3), (3, 5))), ('свобода', ((3, 3), (5, 5)))) for q in qs for x in see(what, q, 0)]; assert max(abs(x - 0.05) for x in false) < 0.01, false
    V.update({'step': ru(step, 3), 'stepmax': ru(max(price), 3), 'steps3': 24, 'steps5': 40, 'usd3': ru(24 * step), 'usd5': ru(40 * step), 'usd3more': ru(30 * step), 'usd5more': ru(50 * step), 'pair5': ru((3.2 - X.SPARE * X.CHAIN * 2) / 8, 2), 'chain': ru(X.CHAIN, 2)})
    whole = [x['читатели'][q]['строго']['исчезнет, строк'] / sum(len(T.filled(t.split('\n'))) for t in T.bodies()[n][2].values()) for n, x in c['тела'].items() if n.startswith('haiku-yaml') for q in 'AB']; V['gonelow'], V['gonehigh'] = pc(min(whole)), pc(max(whole)); V['ok'] = 95; V['checks'] = checks(); return V


def main():
    V = values(); text = open(f'{HOME}/plan-branches.tmpl.md').read(); lost = sorted({m for m in re.findall(r'⟦(\w+)⟧', text) if m not in V and m != 'print'}); idle = sorted(set(V) - set(re.findall(r'⟦(\w+)⟧', text)))
    if lost: sys.exit(f'нет значений: {lost}')
    n = len(re.findall(r'⟦\w+⟧', text)); text = re.sub(r'⟦(\w+)⟧', lambda m: m[0] if m[1] == 'print' else str(V[m[1]]), text); assert '⟦print⟧' not in A.listed(text) and '⟦print⟧' in text; V['print'] = A.fingerprint(text); text = text.replace('⟦print⟧', V['print']); assert A.fingerprint(text) == V['print']
    os.makedirs(f'{HOME}/labels/plan', exist_ok=True); json.dump(V, open(f'{HOME}/labels/plan/values.json', 'w'), ensure_ascii=False, indent=1); open(f'{HOME}/PLAN-BRANCHES.md', 'w').write(text); print('вставлено', n, 'отпечаток', V['print'], 'не понадобились', idle)


if __name__ == '__main__': main()
