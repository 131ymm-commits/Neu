"""Одноразовый инструмент слияния веток 30.11.2026 (слово автора: «делаеш все сам. сливай»): перенумерация совпавших номеров.
Таблица — journal/renumber_2026-11-30.json; разбор и порядок — docs/2026-11-30_merge_prep.md.
  python3 tools/merge_renumber.py noether   — в ветке cool-noether ДО вливания zealous-carson: в этот момент каждый совпавший номер в её файлах — её собственный
  python3 tools/merge_renumber.py knuth     — ПОСЛЕ вливания eloquent-knuth: заголовки четырёх её записей ERRORS (блок помечен строкой-разделителем)
  python3 tools/merge_renumber.py councils_back — отмена сквозных номеров 84–91 у заседаний 48–55 ветки cool-noether (см. ниже)
  python3 tools/merge_renumber.py check     — после всех шагов: номера записей ERRORS и утверждений не повторяются
Что меняет шаг noether: claims.jsonl (id и ссылки в записях этой ветки), journal/support_bits.json (ключи и ссылки), заголовки девяти записей
journal/ERRORS.md, разделы 24–29 docs/PROJECT_MAP.md, добавления этой ветки в docs/PRIORITY.md и docs/PROPOSALS_INVENTORY.md, точечные замены
в CLAUDE.md и PREPROMPT.md (список EXACT: каждая замена обязана сработать ровно указанное число раз, иначе скрипт останавливается, ничего не записав).
Заседания совета. Шаг noether дал заседаниям 48–55 этой ветки сквозные номера 84–91 — только в таблице и в живых документах, файлы стенограмм
остались под прежними номерами. Через час это отменено шагом councils_back: соседняя сессия берёт следующий номер заседания по именам файлов
(наибольший 83) и заняла бы 84, а номеров 84–91 в именах файлов нет (ERRORS № 280). Заседания 48–55 двух веток различаются веткой, датой и опытом.
Что не меняет: зарегистрированные PREREG, отчёты и их генераторы, стенограммы совета, выгрузки чата, тексты записей ERRORS и DECISIONS, строки ставок."""
import json, os, re, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
T = json.load(open(os.path.join(ROOT, 'journal', 'renumber_2026-11-30.json'), encoding='utf-8'))
CL = T['claims']['map']
ERR_N = {int(k): v for k, v in T['errors'][0]['map'].items()}
ERR_K = {int(k): v for k, v in T['errors'][1]['map'].items()}
CO = {48: 84, 49: 85, 50: 86, 51: 87, 52: 88, 53: 89, 54: 90, 55: 91}   # сквозные номера заседаний шага noether; отменены шагом councils_back, в таблице их больше нет
SEC = {int(k): v for k, v in T['project_map']['sections'].items()}
EDN = {int(k): v for k, v in T['project_map']['editions'].items()}
CL_RE = re.compile(r'C-0(?:79|8\d|9[0-2])\b')
CO_RE = re.compile(r'\b([Сс]овет[а-я]*|[Зз]аседани[а-я]*) (4[89]|5[0-5])\b')
N_TAG = 'ветки cool-noether'
K_TAG = 'ветки eloquent-knuth'


def rd(p): return open(os.path.join(ROOT, p), encoding='utf-8').read()
def base_lines(p):   # число строк файла в main: всё, что ниже, дописано этой веткой
    r = subprocess.run(['git', '-C', ROOT, 'show', f'origin/main:{p}'], capture_output=True, text=True, check=True)
    return len(r.stdout.split('\n')) - 1
def claims_sub(s): return CL_RE.sub(lambda m: CL[m.group(0)], s)
def councils_sub(s):
    s = CO_RE.sub(lambda m: f'{m.group(1)} {CO[int(m.group(2))]} (в файлах — {m.group(2)})', s)
    return re.sub(r'\(([Сс]овет[а-я]*|[Зз]аседани[а-я]*) (\d+) \(в файлах — (\d+)\)\)', r'(\1 \2; в файлах — \3)', s)   # без скобок в скобках


def tail_edit(p, fn):
    """Правит только строки, дописанные этой веткой после общего начала с main; проверяет, что начало совпадает с main побайтно."""
    L = rd(p).split('\n'); n = base_lines(p)
    r = subprocess.run(['git', '-C', ROOT, 'show', f'origin/main:{p}'], capture_output=True, text=True, check=True).stdout.split('\n')[:n]
    assert L[:n] == r, f'{p}: начало файла отличается от main — правка хвоста небезопасна'
    assert not any(CL_RE.search(x) for x in L[:n]), f'{p}: совпавшие номера утверждений в общей части'
    return '\n'.join(L[:n] + fn(L[n:]))


def errors_headers(text, mapping, tag, note, start_pat):
    """Заголовки записей: «## №144 (» → «## №267 [до слияния веток 30.11.2026 — №144 ветки …] (». Перед первой записью блока — пояснение."""
    L = text.split('\n'); first = next(i for i, x in enumerate(L) if re.match(start_pat, x)); seen = []
    for i in range(first, len(L)):
        m = re.match(r'^## №(\d+) \(', L[i])
        if m and int(m.group(1)) in mapping and '[до слияния веток' not in L[i]:
            o = int(m.group(1)); seen.append(o)
            L[i] = f'## №{mapping[o]} [до слияния веток 30.11.2026 — №{o} {tag}] (' + L[i][m.end():]
    assert sorted(seen) == sorted(mapping), f'ожидались заголовки {sorted(mapping)}, найдены {sorted(seen)}'
    return '\n'.join(L[:first] + [note, ''] + L[first:])


NOTE_N = ('> **Слияние веток, 30.11.2026.** Отсюда и до следующей такой пометки — записи ветки `claude/cool-noether-5t2y40` (27–30.11.2026). '
          'Девять из них перенумерованы: их номера совпали с записями ветки `claude/zealous-carson-87we1s`, которые стоят выше под своими номерами. '
          'Соответствие: 144 → 267, 145 → 268, 146 → 269, 147 → 270, 148 → 271, 149 → 272, 238 → 273, 239 → 274, 245 → 275. '
          'Номера 240–244 и 253–262 не совпадали и не менялись. Тексты записей не правились: внутри блока ссылка на № 144–149, 238, 239 или 245 '
          'означает запись этого блока под новым номером, кроме мест, где названа другая ветка («K № 144»; в записи № 273 слова «№ 238 и № 239 (DISTILL-05)» — '
          'о записях ветки Z). Таблица — `docs/2026-11-30_merge_prep.md`, машинный вид — `journal/renumber_2026-11-30.json`.')
NOTE_K = ('> **Слияние веток, 30.11.2026.** Четыре записи ниже — из ветки `claude/eloquent-knuth-3ufwrx` (21–25.11.2026). Их номера 144–147 совпали с записями '
          'двух других веток; новые номера — 276–279. Тексты записей не правились: внутри блока ссылка на № 144–147 означает запись этого блока под новым номером. '
          'Таблица — `docs/2026-11-30_merge_prep.md`.')
NOTE_MAP = ('> **Слияние веток, 30.11.2026.** Разделы 44–49 написаны в ветке `claude/cool-noether-5t2y40` под номерами 24–29 (ред. 18–23). '
            'При слиянии номера приведены к общим: утверждения C-079…C-092 этой ветки стали C-113…C-126, записи ERRORS № 144–149, 238, 239, 245 — № 267–275, '
            'заседания совета 48–55 — 84–91 (файлы стенограмм остались под прежними номерами). Таблица — `docs/2026-11-30_merge_prep.md`.')

# точечные замены: (файл, было, стало, сколько раз)
EXACT = [
    ('CLAUDE.md', '(предложение совета 49 после ERRORS № 148; слова автора, 29.11.2026: «правило принять.»):',
     '(предложение совета 85 — в файлах заседание 49 — после ERRORS № 271; слова автора, 29.11.2026: «правило принять.»):', 1),
    ('CLAUDE.md', 'в эту ветку перенесено 29.11, ERRORS № 238 этой ветки.)', 'в ветку `cool-noether` перенесено 29.11, ERRORS № 273.)', 1),
    ('CLAUDE.md', 'а не повтор кода критика (ERRORS № 146).', 'а не повтор кода критика (ERRORS № 269).', 1),
    ('PREPROMPT.md', '**Ссылки.** «№ N» — запись `journal/ERRORS.md` этой ветки, «Z № N» — ветки `zealous-carson`, «K № N» — ветки `eloquent-knuth`. В трёх ветках номера записей пересекаются.',
     '**Ссылки.** Ветки слиты 30.11.2026, номера записей `journal/ERRORS.md` едины: «№ N» — запись общего журнала. Пометки «Z» и «K» оставлены как указание, из какой ветки запись '
     '(`zealous-carson`, `eloquent-knuth`). Совпавшие номера переведены: записи этой ветки (`cool-noether`) № 144–149, 238, 239, 245 стали № 267–275, записи ветки K № 144–147 — № 276–279, '
     'утверждения C-079…C-092 этой ветки — C-113…C-126, её заседания совета 48–55 — 84–91 (файлы стенограмм остались под прежними номерами). Ниже стоят новые номера. '
     'Таблица — `docs/2026-11-30_merge_prep.md`.', 1),
    ('PREPROMPT.md', 'замедлил прогон в 1,5–3 раза (№ 149, п. 4).', 'замедлил прогон в 1,5–3 раза (№ 272, п. 4).', 1),
    ('PREPROMPT.md', 'и sha256 входных файлов (совет 51).', 'и sha256 входных файлов (совет 87; в файлах — 51).', 1),
    ('PREPROMPT.md', 'при оценке 11–22 минуты (совет 55).', 'при оценке 11–22 минуты (совет 91; в файлах — 55).', 1),
    ('PREPROMPT.md', 'передаётся в код анализа (№ 245 этой ветки).', 'передаётся в код анализа (№ 275).', 1),
    ('PREPROMPT.md', 'и прогоны шли в контейнере (№ 238).', 'и прогоны шли в контейнере (№ 273).', 1),
    ('PREPROMPT.md', '(правило ветки Z от 29.11, перенесено сюда 30.11; CLAUDE.md, «Работа и очереди»). До 30.11 номера здесь велись по ветке: № 238–245, C-079…C-092 и советы 48–55 совпадают с номерами ветки Z — их сводит таблица при слиянии. Ссылка на запись другой ветки — с её именем («Z № 164»).',
     '(правило ветки Z от 29.11; CLAUDE.md, «Работа и очереди»). Ветки слиты 30.11.2026 (слово автора: «делаеш все сам. сливай»); совпавшие номера сведены таблицей `docs/2026-11-30_merge_prep.md` (машинный вид — `journal/renumber_2026-11-30.json`). Следующие свободные номера на момент слияния: запись ERRORS № 280, утверждение C-127, заседание совета 92.', 1),
    ('PREPROMPT.md', '- Сверить `docs/PROGRAM.md` (единая очередь; пока он есть только в ветке Z) и CLAUDE.md других веток: правило автора может быть записано там.',
     '- Сверить `docs/PROGRAM.md` (единая очередь) и CLAUDE.md невлитых веток: правило автора может быть записано там.', 1),
    ('PREPROMPT.md', 'требуют отдельного поиска контрпримера (K № 145, 147).', 'требуют отдельного поиска контрпримера (K № 277, 279).', 1),
    ('PREPROMPT.md', 'до PREREG (№ 149, п. 2; совет 50).', 'до PREREG (№ 272, п. 2; совет 86, в файлах — 50).', 1),
    ('PREPROMPT.md', 'Например, совет 49: 997 529 токенов', 'Например, совет 85 (в файлах — 49): 997 529 токенов', 1),
    ('PREPROMPT.md', 'KAGGLE-01, совет 53 — зарегистрированный K4', 'KAGGLE-01, совет 89 (в файлах — 53) — зарегистрированный K4', 1),
    ('PREPROMPT.md', 'только для вердикта эквивалентности (№ 239 этой ветки).', 'только для вердикта эквивалентности (№ 274).', 1),
    ('PREPROMPT.md', 'с номером строки (№ 239).', 'с номером строки (№ 274).', 1),
    ('PREPROMPT.md', 'голосование советов 49 и 60 сорвалось на лимите.', 'голосование советов 85 (в файлах — 49) и 60 сорвалось на лимите.', 1),
    ('PREPROMPT.md', '| № 84 → 104 → 109 → 122 → 133 → 145 → 148; Z № 160', '| № 84 → 104 → 109 → 122 → 133 → 268 → 271; Z № 160', 1),
    ('PREPROMPT.md', '| № 89, 95, 145, 149; Z № 158', '| № 89, 95, 268, 272; Z № 158', 1),
    ('PREPROMPT.md', '| № 140 → 141, 148, 149 |', '| № 140 → 141, 271, 272 |', 1),
    ('PREPROMPT.md', '| № 146, 147, 149 (п. 6); Z № 230 |', '| № 269, 270, 272 (п. 6); Z № 230 |', 1),
    ('PREPROMPT.md', '| № 147 (п. 8) → 149 (п. 4) |', '| № 270 (п. 8) → 272 (п. 4) |', 1),
]
# после регулярных замен в разделах карты этой ветки
MAP_EXACT = [
    ('(ERRORS № 147).', '(ERRORS № 270).', 1), ('(ERRORS № 148):', '(ERRORS № 271):', 1), ('(ERRORS № 245).', '(ERRORS № 275).', 1),
    ('реестр — C-122…C-125 этой ветки.', 'реестр — C-122…C-125 (до слияния веток — C-088…C-091).', 1),
    ('Новое утверждение — C-126 этой ветки;', 'Новое утверждение — C-126 (до слияния веток — C-092);', 1),
]


def exact(text, old, new, n, where):
    assert text.count(old) == n, f'{where}: «{old[:70]}…» встречается {text.count(old)} раз, ожидалось {n}'
    return text.replace(old, new)


def step_noether():
    out = {}
    # 1. реестр: записи этой ветки — строки после общих с main
    def f_claims(tail):
        assert all(json.loads(x)['id'] in CL for x in tail if x.strip()), 'в хвосте claims.jsonl есть запись не из таблицы'
        return [claims_sub(x) for x in tail]
    out['claims.jsonl'] = tail_edit('claims.jsonl', f_claims)
    # 2. веса опор: ключи и ссылки (в main этих ключей нет)
    sb = rd('journal/support_bits.json'); old_keys = set(json.loads(sb)) & set(CL)
    assert old_keys == set(CL), f'в весах нет ключей {sorted(set(CL) - old_keys)}'
    out['journal/support_bits.json'] = claims_sub(sb)
    assert set(CL.values()) <= set(json.loads(out['journal/support_bits.json'])) and not CL_RE.search(out['journal/support_bits.json'])
    # 3. журнал ошибок: заголовки девяти записей и пояснение перед блоком
    out['journal/ERRORS.md'] = errors_headers(rd('journal/ERRORS.md'), ERR_N, N_TAG, NOTE_N, r'^## №144 \(27\.11\.2026')
    # 4. карта проекта: разделы 24–29 этой ветки
    def f_map(tail):
        i0 = next(i for i, x in enumerate(tail) if x.startswith('## 24. Дополнение 27.11.2026'))
        assert not any(CL_RE.search(x) or CO_RE.search(x) for x in tail[:i0])
        body = []; heads = []
        for x in tail[i0:]:
            m = re.match(r'^## (\d+)\. Дополнение ', x)
            if m:
                s = int(m.group(1)); e = re.search(r'\(ред\. (\d+)\)', x); assert s in SEC and e and int(e.group(1)) in EDN, x[:80]
                x = f'## {SEC[s]}. Дополнение ' + x[m.end():]; x = x.replace(f'(ред. {e.group(1)})', f'(ред. {EDN[int(e.group(1))]})', 1); heads.append(s)
            body.append(councils_sub(claims_sub(x)))
        assert heads == sorted(SEC), f'разделы карты: {heads}'
        t = '\n'.join(body)
        for old, new, n in MAP_EXACT: t = exact(t, old, new, n, 'docs/PROJECT_MAP.md')
        return tail[:i0] + [NOTE_MAP, ''] + t.split('\n')
    out['docs/PROJECT_MAP.md'] = tail_edit('docs/PROJECT_MAP.md', f_map)
    # 5. «кто раньше» и опись предложений: добавления этой ветки
    out['docs/PRIORITY.md'] = tail_edit('docs/PRIORITY.md', lambda tail: [claims_sub(x) for x in tail])
    out['docs/PROPOSALS_INVENTORY.md'] = tail_edit('docs/PROPOSALS_INVENTORY.md', lambda tail: [councils_sub(claims_sub(x)) for x in tail])
    # 6. точечные замены в правилах
    for p in sorted({e[0] for e in EXACT}):
        t = rd(p)
        for f, old, new, n in EXACT:
            if f == p: t = exact(t, old, new, n, p)
        out[p] = t
    for p, t in out.items(): open(os.path.join(ROOT, p), 'w', encoding='utf-8').write(t)
    print('перенумерация ветки cool-noether: изменено файлов', len(out)); [print('  ', p) for p in out]


def step_knuth():
    p = 'journal/ERRORS.md'
    t = errors_headers(rd(p), ERR_K, K_TAG, NOTE_K, r'^## №144 \(2[1-5]\.11\.2026')
    open(os.path.join(ROOT, p), 'w', encoding='utf-8').write(t); print('перенумерация записей ERRORS ветки eloquent-knuth: 4 заголовка')


BACK_EXACT = [
    ('CLAUDE.md', '(предложение совета 85 — в файлах заседание 49 — после ERRORS № 271;', '(предложение совета 49 ветки `cool-noether` после ERRORS № 271;', 1),
    ('PREPROMPT.md', '(совет 87; в файлах — 51).', '(совет 51 ветки `cool-noether`).', 1),
    ('PREPROMPT.md', '(совет 91; в файлах — 55).', '(совет 55 ветки `cool-noether`).', 1),
    ('PREPROMPT.md', '(№ 272, п. 2; совет 86, в файлах — 50).', '(№ 272, п. 2; совет 50 ветки `cool-noether`).', 1),
    ('PREPROMPT.md', 'Например, совет 85 (в файлах — 49): 997 529 токенов', 'Например, совет 49 ветки `cool-noether`: 997 529 токенов', 1),
    ('PREPROMPT.md', 'KAGGLE-01, совет 89 (в файлах — 53) — зарегистрированный K4', 'KAGGLE-01, совет 53 ветки `cool-noether` — зарегистрированный K4', 1),
    ('PREPROMPT.md', 'голосование советов 85 (в файлах — 49) и 60 сорвалось на лимите.', 'голосование советов 49 (ветки `cool-noether`) и 60 сорвалось на лимите.', 1),
    ('PREPROMPT.md', 'утверждения C-079…C-092 этой ветки — C-113…C-126, её заседания совета 48–55 — 84–91 (файлы стенограмм остались под прежними номерами). Ниже стоят новые номера.',
     'утверждения C-079…C-092 этой ветки — C-113…C-126. Ниже стоят новые номера. Заседания совета 48–55 есть в двух ветках (`zealous-carson`, 13–14.11, и `cool-noether`, 28–29.11); номера им не меняли, '
     'ссылка на заседание ветки `cool-noether` — с её именем.', 1),
    ('PREPROMPT.md', 'запись ERRORS № 280, утверждение C-127, заседание совета 92.', 'запись ERRORS № 281, утверждение C-127, заседание совета 84.', 1),
    ('docs/PROJECT_MAP.md', 'заседания совета 48–55 — 84–91 (файлы стенограмм остались под прежними номерами). Таблица',
     'Заседания совета 48–55 в этих разделах — заседания ветки `cool-noether` (28–29.11.2026: CHILD-01, CHILD-01R, KAGGLE-01, CHILD-02), а не одноимённые заседания ветки `zealous-carson` (13–14.11.2026); номера заседаний не менялись. Таблица', 1),
    ('docs/PROPOSALS_INVENTORY.md', 'Номера утверждений и заседаний совета в них приведены к общим (C-113…C-126; советы 84–91, прежний номер — в скобках); таблица',
     'Номера утверждений в них приведены к общим (C-113…C-126). Советы 48–55 в этих пополнениях — заседания ветки `cool-noether` (28–29.11.2026), а не одноимённые заседания ветки `zealous-carson`; таблица', 1),
    ('journal/DECISIONS.md', 'и советы 48–55 — прежние номера ветки `cool-noether` (после слияния — C-113…C-126, № 267–275 и 84–91). Таблица',
     '— прежние номера ветки `cool-noether` (после слияния — C-113…C-126 и № 267–275); советы 48–55 в записях ниже — заседания ветки `cool-noether` (28–29.11.2026), номера заседаний не менялись. Таблица', 1),
]
BACK_RE = [(re.compile(r'\b([Сс]овет[а-я]*|[Зз]аседани[а-я]*) (8[4-9]|9[01]) \(в файлах — (4[89]|5[0-5])\)'), r'\1 \3'),
           (re.compile(r'\(([Сс]овет[а-я]*|[Зз]аседани[а-я]*) (8[4-9]|9[01]); в файлах — (4[89]|5[0-5])\)'), r'(\1 \3)')]


def step_councils_back():
    out = {}
    for p in ('docs/PROJECT_MAP.md', 'docs/PROPOSALS_INVENTORY.md'):
        t = rd(p); n = 0
        for rx, rep in BACK_RE:
            t, k = rx.subn(rep, t); n += k
        out[p] = t; print(f'{p}: возвращено упоминаний заседаний {n}')
    for f, old, new, n in BACK_EXACT:
        t = out.get(f) or rd(f); out[f] = exact(t, old, new, n, f)
    for p, t in out.items():
        assert 'в файлах —' not in t or p == 'PREPROMPT.md', p
        open(os.path.join(ROOT, p), 'w', encoding='utf-8').write(t)
    print('отмена сквозных номеров заседаний: изменено файлов', len(out))


def step_check():
    nums = [int(m.group(1)) for x in rd('journal/ERRORS.md').split('\n') for m in [re.match(r'^## №\s*(\d+)', x)] if m]
    dup = sorted({n for n in nums if nums.count(n) > 1})
    adds = [json.loads(x)['id'] for x in rd('claims.jsonl').split('\n') if x.strip() and json.loads(x)['op'] == 'add']
    dupc = sorted({c for c in adds if adds.count(c) > 1})
    want = [f'C-{i:03d}' for i in range(1, len(adds) + 1)]
    print(f'ERRORS: записей {len(nums)}, наибольший № {max(nums)}, повторов {len(dup)} {dup[:10]}; пропуски: {sorted(set(range(1, max(nums) + 1)) - set(nums))[:20]}')
    print(f'реестр: утверждений {len(adds)}, наибольшее {max(adds)}, повторов {len(dupc)} {dupc[:10]}; номера подряд от C-001: {sorted(adds) == want}')
    sys.exit(1 if dup or dupc or sorted(adds) != want else 0)


if __name__ == '__main__':
    {'noether': step_noether, 'knuth': step_knuth, 'councils_back': step_councils_back, 'check': step_check}[sys.argv[1]]()
