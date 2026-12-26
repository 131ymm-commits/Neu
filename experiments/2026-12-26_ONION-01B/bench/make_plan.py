"""ONION-01B, шаг 2: числа плана - из файлов бесплатных заданий в шаблон plan-branches.tmpl.md. Запуск: python3 make_plan.py. Имя ⟦...⟧ без значения - ошибка."""
import glob, json, lzma, os, re, statistics as st, sys

HERE = os.path.dirname(os.path.abspath(__file__)); HOME = os.path.dirname(HERE); G = os.path.join(HERE, '../../../gha_out'); sys.path.insert(0, HERE)
import branch_sets as S, branches as X, shared_docs as D, texts as T     # noqa: E402

load = lambda f: json.load(open(f)); ru = lambda x, d=1: f'{x:.{d}f}'.replace('.', ','); pc = lambda x, d=0: ru(100 * x, d); FOUR = S.FOUR; low = lambda v: v[0].lower() + v[1:]


def rows():
    """Список отличий. Числа - сколько ответов меняет одно правило на всех входах программы (one_read.py по файлу onion01b_sets/one-new.json.xz)."""
    n = load(f'{HOME}/labels/read-one-new.json'); by = lambda p, r: n[p]['по правилам']['только ' + r]; how = lambda p, r, k: n[p]['правило и как'].get(f'{r} / {k}', 0); of = {p: n[p]['случаев'] for p in FOUR}
    refuse, back, sense = (how('remarshal', 'read', k) for k in ('отказ стал ответом', 'ответ стал отказом', 'смысл')); assert refuse + back + sense == by('remarshal', 'read') and by('cfn-flip', 'tabs') == 0
    for p in FOUR: assert n[p]['по правилам']['нет правил'] == 0 and n[p]['по правилам']['все'] == n[p]['изменилось'] == n[p]['по правилам']['все, второй раз'], p
    v = [('shyaml', 'буквы любых алфавитов печатаются буквами, как уже делают cfn-flip и remarshal', r'`"\u0434\u0430"` → `да`', by('shyaml', 'letters'), 'вид'),
         ('shyaml', 'текст с переносами строк — в двойных кавычках, тоже как у них', r"`'a⏎⏎⏎  b'` → `"r'"a\n\nb"`', by('shyaml', 'breaks'), 'вид'),
         ('shyaml', 'после одиночного значения — строка `...`, слово под меткой — в кавычках; так обещает справка shyaml и так печатает одиночное значение cfn-flip', "`!secret pw` → `!secret 'pw'`", by('shyaml', 'python'), 'вид'),
         ('cfn-flip', 'пункты списка печатаются без отступа, как у shyaml и remarshal', '`b:⏎  - 1` → `b:⏎- 1`', by('cfn-flip', 'lists'), 'вид'),
         ('cfn-flip', 'запись `<<:` (вставить общий блок) раскрывается, как у остальных', 'отказ → ответ', by('cfn-flip', 'merge'), 'ответ вместо отказа'),
         ('remarshal', 'слова, похожие на «да», число или время, — в кавычках, под меткой тоже; длинный текст переносится на новую строку в другом месте; при `--indent` после дефиса один пробел; после одиночного значения — `...`', "`- yes` → `- 'yes'`", by('remarshal', 'write'), 'вид'),
         ('remarshal', 'читает YAML по правилам версии 1.1, как остальные три', '`on` → `true`, `010` → `8`, `1:30` → `90`', back + sense, '**смысл**'),
         ('remarshal', 'если ключ повторён, остаётся последний, как у остальных', 'отказ → ответ', refuse, 'ответ вместо отказа'),
         ('yamale', 'незнакомая метка (`!secret pw`) больше не роняет проверку: значение проверяется без неё; остальные три программы такие метки принимают', 'падение → ответ', by('yamale', 'tags'), 'ответ вместо падения')]
    out = ['| № | кто меняется | что | было → станет | ответов | что меняется |', '|---|---|---|---|---|---|'] + [f'| {i} | {p} | {a} | {b} | {k} из {of[p]} | {c} |' for i, (p, a, b, k, c) in enumerate(v, 1)]
    out.append(f'| {len(v) + 1} | разные | мелочи, до которых не дошёл ни один вход: cfn-flip принимает табуляцию внутри JSON; remarshal отказывается от списка в роли ключа, `!!omap` читает списком пар, множество печатает по порядку; yamale принимает знак `=` как слово | — | 0 | — |')
    return '\n'.join(out), '; '.join(f'у {p} {n[p]["изменилось"]} из {of[p]}' for p in FOUR), of


def power(j):
    """Доля испытаний, где правило чтения увидело бы прирост (нижний край выше нуля)."""
    sds = sorted({float(re.search(r'разброс ([\d.]+)', k)[1]) for k in j}); pick = lambda a, b, sd, e: j[f'{a} и {b} тел, разброс {sd}, прирост {e}']; out = ['| настоящий прирост, пунктов | ' + ' | '.join(f'разброс {ru(sd)}: 3 и 3 тела | 5 и 5' for sd in sds) + ' |', '|---|' + '---|---|' * len(sds)]
    for e in (0, 4, 6, 8, 10, 15): out.append(f'| {e} | ' + ' | '.join(f'{pc(pick(3, 3, sd, e)["выше нуля"])} % | {pc(pick(5, 5, sd, e)["выше нуля"])} %' for sd in sds) + ' |')
    big = lambda a, b, sd: pick(a, b, sd, 12).get('крупный прирост', 0)
    return '\n'.join(out), sds, pick, big


def checks():
    d = f'{G}/onion01b_dry'; r = load(f'{G}/onion01b_sets/sets-report.json'); m = load(f'{G}/onion01b_mut/mutants.json'); old = {}
    for i in range(1, 6): old |= load(f'{G}/onion01_mut{i}/mutants.json')
    log = open(f'{d}/log.txt', encoding='utf-8').read(); ok = re.search(r'сверок (\d+), расхождений 0\b', log); assert ok, 'сухой прогон с расхождениями'; assert 'испорченная правда остановила стенд, как и должна' in log
    loader = load(f'{d}/loader.json'); total = sum(r[p][x]['случаев'] for p in FOUR for x in ('открытые', 'закрытые')); assert not any(r[p]['ответ первой ветви не тот, что в пилоте'] or any(r[p]['выпали'].values()) for p in FOUR)
    kill = lambda j, p, x='закрытые': j[p]['итог'][x]; assert all(m[p]['итог']['копия не прошла'] == 0 for p in FOUR)
    return f'''- *Наборы.* Все {total} входов дали в обеих ветвях один и тот же ответ при двух прогонах; у исходных программ ответы на случаях пилота те же, что были. Не выпал ни один вход.
- *Эталон ветви «правило»* (`bench/one/_one.py`). С выключенными правилами он отвечает ровно как исходные программы; каждый изменившийся ответ объясняется названным правилом.
- *Хватает ли слов просьбы.* В просьбе правила описаны через PyYAML. {loader_words(loader)}
- *Сухой прогон на заглушках*, без платных вызовов: {ok[1]} сверок с заранее известным исходом, расхождений нет. Если в теле лежат исходные программы, ветвь «точно» решает всё, а «правило» проваливает ровно те случаи, где ветви расходятся; если лежит эталон — наоборот. Проверены продолжение после обрыва, остановка по деньгам, закрытая сеть; ключа и файлов стенда из контейнера не видно. На заглушке с известной долей общих строк мера дала её точно. Первый такой прогон дал 27 расхождений (лог — коммит `304847a6`), причин оказалось две, обе вне стенда: заглушка не копировала сведений о пакете remarshal, без которых тот не запускается, а проверка читала вместо просьбы общую для всех вводную.
- *Испорченная правда.* В закрытых ответах испорчен один: стенд отказался до первого вызова.
- *Мутанты.* Из 40 испорченных копий каждой программы закрытые проверки ловят: ''' + ', '.join(f'{p} {kill(m, p)} (в пилоте {kill(old, p)})' for p in FOUR) + '.'


def loader_words(j):
    """Правила в просьбе описаны через PyYAML на Python, эталон читает той же библиотекой на C: где ответы разные, модель вывести ответ из просьбы не может."""
    r = load(f'{G}/onion01b_sets/sets-report.json'); total = sum(r[p][x]['случаев'] for p in FOUR for x in ('открытые', 'закрытые')); bad = {k[5:]: [x['id'] for x in v] for k, v in j.items() if k.startswith('rule ') and v}; n = sum(map(len, bad.values()))
    return f'Если читать буквально по этим словам, без библиотеки на C, ответы те же на {total - n} входах из {total}' + ('.' if not n else ': ' + '; '.join(f'у {p} расходятся {len(v)} (№ {", ".join(v)})' for p, v in bad.items()) + '.')


def values():
    p = load(f'{G}/onion01b_dry/power.json'); r = load(f'{G}/onion01b_sets/sets-report.json'); c = load(f'{HOME}/labels/count.json'); b = [x for x in load(f'{G}/onion01_build/build/summary.json') if x['набор'] == 'yaml' and 'цена' in x]; assert len(b) == 12
    price = [x['цена'] for x in b]; step = st.mean(price); main = p['главная']; V = {'now': ru(main['среднее']), 'top': '–'.join(sorted({ru(100 * x if x <= 1 else x, 0) for x in p['если слить']})), 'sd': ru(main['разброс']), 'trials': f'{p["испытаний"]:,}'.replace(',', ' ')}
    V.update({f'p{n[-1]}': pc(x['главная'], 1) for n, x in p['пилот'].items()}); V['shared'] = r['shyaml']['открытые']['из них общих'] + r['shyaml']['закрытые']['из них общих']; V['gone'] = sum(map(len, S.BEYOND.values()))
    for k, part in (('open', 'открытые'), ('closed', 'закрытые')): v = [r[q][part]['случаев'] for q in FOUR]; V[k + 'min'], V[k + 'max'] = min(v), max(v)
    V['rules'], V['changed'], _ = rows(); V['power'], sds, pick, big = power(p['мощность'])
    see = lambda a, sd, e=8: pc(pick(a, a, sd, e)['выше нуля']); V['powerwords'] = f'В таблице — доля испытаний, где правило увидело бы прирост. При настоящих 8 пунктах три тела на ветвь заметят его в {see(3, sds[0])} % случаев, если разброс останется как в пилоте, и в {see(3, sds[2])} %, если вырастет до {ru(sds[2], 0)}; пять тел — в {see(5, sds[0])} и {see(5, sds[2])} %. Поэтому прошу автора разрешить **пять тел на ветвь вместо трёх**, в тех же 4 евро. Если автор оставит три, план тот же.'
    V.update({'step': ru(step, 3), 'stepmax': ru(max(price), 3), 'steps3': 24, 'steps5': 40, 'usd3': ru(24 * step), 'usd5': ru(40 * step), 'pair5': ru((3.2 - X.SPARE * X.CHAIN * 2) / 8, 2)})
    whole = [x['читатели'][q]['строго']['исчезнет, строк'] / sum(len(T.filled(t.split('\n'))) for t in T.bodies()[n][2].values()) for n, x in c['тела'].items() if n.startswith('haiku-yaml') for q in 'AB']; V['gonelow'], V['gonehigh'] = pc(min(whole)), pc(max(whole)); V['ok'] = 95; V['checks'] = checks(); return V


def main():
    V = values(); text = open(f'{HOME}/plan-branches.tmpl.md').read(); lost = sorted({m for m in re.findall(r'⟦(\w+)⟧', text) if m not in V})
    if lost: sys.exit(f'нет значений: {lost}')
    os.makedirs(f'{HOME}/labels/plan', exist_ok=True); json.dump(V, open(f'{HOME}/labels/plan/values.json', 'w'), ensure_ascii=False, indent=1)
    open(f'{HOME}/PLAN-BRANCHES.md', 'w').write(re.sub(r'⟦(\w+)⟧', lambda m: str(V[m[1]]), text)); print('вставлено', len(re.findall(r'⟦\w+⟧', text)))


if __name__ == '__main__': main()
