#!/usr/bin/env python3
"""Сверка docs/EVALUATOR.md и docs/2027-01-02_course.md: место с числом ищется в тексте и в источнике.

Запуск: python3 -B docs/2027-01-02_course/check_texts.py
Источники: claims.jsonl (claim:C-NNN), файлы репозитория (file:путь), соседние ветки
(zc:путь, zc-claim:, pp-claim:, pa-claim:, nm-claim:), числа из json считаются здесь же.
"""
import json, math, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = (ROOT / 'docs/EVALUATOR.md').read_text(encoding='utf-8')
COURSE = (ROOT / 'docs/2027-01-02_course.md').read_text(encoding='utf-8')
REFS = {'zc': 'origin/claude/zealous-carson-87we1s', 'pp': 'origin/claude/practical-pasteur-86vf4h',
        'pa': 'origin/claude/pensive-albattani-hzfvhj', 'nm': 'origin/claude/nice-mayer-hnhuq8'}


def norm(s):
    return re.sub(r'\s+', ' ', s.replace('\u00a0', ' ').replace('**', '').replace('`', ''))


def git(path, ref='zc'):
    return subprocess.run(['git', '-C', str(ROOT), 'show', f'{REFS[ref]}:{path}'], check=True,
                          capture_output=True, text=True).stdout


def claims(text):
    out = {}
    for line in text.splitlines():
        r = json.loads(line)
        if 'text' in r:
            out.setdefault(r['id'], r['text'])
    return out


MINE = claims((ROOT / 'claims.jsonl').read_text(encoding='utf-8'))
THEIRS = {k: claims(git('claims.jsonl', k)) for k in REFS}
CACHE = {}


def source(spec):
    if spec not in CACHE:
        kind, _, rest = spec.partition(':')
        if kind.endswith('-claim'):
            CACHE[spec] = norm(THEIRS[kind[:2]][rest])
        else:
            CACHE[spec] = norm({'claim': lambda: MINE[rest], 'zc': lambda: git(rest),
                                'file': lambda: (ROOT / rest).read_text(encoding='utf-8')}[kind]())
    return CACHE[spec]


def ru(x, n=2, sign=False):
    s = f'{x:+.{n}f}' if sign else f'{x:.{n}f}'
    return s.replace('.', ',').replace('-', '−')


def kappa(k, n=40001, a=9.0):
    """E наибольшего из k нормальных: ∫ x k φ Φ^(k−1) dx."""
    h = 2 * a / (n - 1)
    return sum(x * k * math.exp(-x * x / 2) / math.sqrt(2 * math.pi)
               * (0.5 * (1 + math.erf(x / math.sqrt(2)))) ** (k - 1)
               for x in (-a + i * h for i in range(n))) * h


post = json.loads((ROOT / 'gha_out/judge00b/posthoc.json').read_text(encoding='utf-8'))
G, ASK, VOTE = post['groups'], post['ask'], post['votes']
LINUX = 'file:experiments/2026-11-17_LINUX-01/NOTE-LINUX-01.md'
REV = 'file:docs/2026-12-30_program_review.md'
CVO = 'zc:experiments/2026-12-09_CVO-01/REPORT-CVO-01.md'
JREP = 'file:experiments/2027-01-02_JUDGE-00/REPORT.md'
LEAN = 'file:gha_out/neu_math2/check.txt'

PLACES = [  # (место в тексте, источник, что должно стоять в источнике)
    ('22 теоремы об оценщике', LEAN, 'главных теорем: 22, на обычных основаниях: 22'),
    ('ещё два проверяльщика', LEAN, 'con-leche: accepted'),
    ('ещё два проверяльщика', LEAN, 'nanoda: Checked'),
    ('100 из 100', 'claim:C-029', '100 из 100'),
    ('96 из 96', 'claim:C-030', '96 из 96'),
    ('174 из 174', 'claim:C-031', '174 из 174'),
    ('самообман 0 (CVO-01)', CVO, '| SK_grf | то же, значения считает сама формула | 0,9802 | 0,0198 | 0,0000 |'),
    ('по 93 задачи из 101', CVO, 'оба решили 93 задачи из 101'),
    ('310 порч из 311', LINUX, 'Из 311 мутантов, меняющих поведение, сравнение с оригиналом поймало 310'),
    ('это число почти задано устройством опыта', REV, 'это число почти задано устройством опыта'),
    ('замечена 1 из 10', REV, '1 порчу из 10'),
    ('213 порч из 311', LINUX, 'тесты KUnit модуля — 213'),
    ('2 из 10 (ONION-09)', REV, '2 порчи из 10'),
    ('482 из 511', 'file:experiments/2026-12-31_ONION-17B/REPORT-ONION-17B.md', '482 из 511'),
    ('210 раз из 211', 'claim:C-149', '210 из 211'),
    ('333 раза из 347', 'claim:C-149', '333 раза из 347'),
    ('от 0,505 до 0,579', 'claim:C-069', 'от 0,505 до 0,579'),
    ('+0,020 → −0,001', 'claim:C-021', '−0,001 [−0,006; 0,004] против +0,020'),
    ('выбор хуже (C-022)', 'claim:C-022', 'ухудшает ИОИ'),
    ('нарушений нет в 63 клетках', JREP, '0 клеток из 63'),
    ('свежий экзамен | C-024', 'claim:C-024', 'SAME32 лучше FIXED32'),
    ('экзамен раз в восемь поколений не помог', 'claim:C-117', 'экзамен в каждом восьмом поколении завышения не снизил'),
    ('C-126 (игрушечный мир)', 'claim:C-126', 'экзамен снижает позднее завышение показателя сильнее паузы'),
    ('понижение улучшило Брайер на 0,11', 'zc-claim:C-131', 'Δ1 = −0,1106'),
    ('0,187 → 0,000 и 0,805 → 0,504', JREP, 'с 0,187 до 0,000 (Pythia) и с 0,805 до 0,504'),
    ('от 0,049 до 0,158 (C-102)', 'claim:C-102', 'CONF 0,1578, SHIFT 0,0877, POST-CV 0,0822, ONE-BEST 0,0630, FIXED 0,0490'),
    ('0 из 40 (C-072)', 'claim:C-072', '0 из 40 при именах'),
    ('18 из 40 (C-070)', 'claim:C-070', '18 из 40'),
    ('C-105: на 0,028', 'claim:C-105', '+0,0282'),
    ('C-106: на 0,025', 'claim:C-106', '+0,0250'),
    ('80 из 80 (C-128)', 'claim:C-128', '80/80'),
    ('0,24–0,27 против 0,051', 'claim:C-088', 'обманываются на 0,24–0,27, собственная уверенность головы (CONF) — на 0,051'),
    ('увереннее была та, что чаще ошибалась (C-143, C-147)', 'claim:C-147', 'увереннее та из двух групп, что чаще ошибается'),
    ('Брайер +0,031 (C-028)', 'claim:C-028', 'Брайер +0,031'),
    ('(C-038)', 'claim:C-038', 'одна голова на effort high'),
    ('C-014 — всё ещё план', 'file:CLAIMS.md', '| C-014 |'),
    ('440 МБ в 24 КБ', 'file:experiments/2026-12-29_ONION-13/REPORT.md', '440 МБ превращались в 24 КБ'),
    ('не решено (СЛОН-01R, C-142)', 'file:docs/PROGRAM.md', 'Не решено: группа 50 папок из 76, одна голова 39'),
    ('до 0,069', JREP, 'на 0,069 при восьми'),
    ('не больше чем на 0,012', JREP, 'не больше чем на 0,012'),
    ('199 задач, 8 планов', JREP, '199 задач о складе по 8 планов'),
    ('Подтвердилось в одном тесте из двух (OCSHUF-01)', 'zc:experiments/2026-11-30_OCSHUF-01/REPORT-OCSHUF-01.md',
     '«больше» в одном тесте, «не решено» в другом'),
    ('такой исход почти задан устройством опыта', 'zc-claim:C-131', 'знак почти задан свойством сред'),
    ('заявила 112 при 17,8', 'file:docs/PROJECT_MAP.md', 'например, 112 против 17,8'),
    ('не поймало ни одной из 9 ошибок (разных шесть)', 'file:reviewer/rounds/2027-01-02_MATH_1/findings.md', '0 из 9'),
    ('разница 0,00, с точностью до ±0,08', CVO, '+0,0000 [−0,0780; +0,0780]'),
]
ONION10 = 'file:experiments/2026-12-28_ONION-10/REPORT.md'
COURSE_PLACES = [
    ('18 программ в одном файле заняли 0,72', ONION10, 'химера — 983 МБ. Это 0,72, а граница была 0,67'),
    ('18 программ в одном файле', ONION10, 'В одном файле все 18 консольных программ'),
    ('одной программе из четырёх', 'file:experiments/2026-12-31_ONION-17B/REPORT-ONION-17B.md', 'В hexyl кусок скопирован целиком'),
    ('377 против 259 из 400 (C-151)', 'claim:C-151', '377 из 400 против 259 из 400'),
    ('разница не больше 0,15 (C-153', 'claim:C-153', 'отличается не больше чем на 0,15'),
    ('31 перевод из 33', REV, '31 перевод из 33'),
    ('30 из 30 и 16 из 16', 'file:docs/PROJECT_MAP.md', '30/30, 16/16'),
    ('Ракету в Factorio головы запустили', 'file:docs/PROJECT_MAP.md', 'Ракета запущена'),
    ('заявил 112, завод дал 17,8', 'file:docs/PROJECT_MAP.md', 'например, 112 против 17,8'),
    ('Вспомогательные головы помогают', 'claim:C-016', 'в основном неспецифичный'),
    ('гипотеза C-134 той ветки', 'pp-claim:C-134', 'один мозг, видящий весь вход, лучше всех форм социума при каждом бюджете'),
    ('гипотеза C-132 там же', 'pp-claim:C-132', 'хуже случайного кандидата'),
    ('23 клетки из 24', 'pa-claim:C-136', '23 клетки блока 1 из 24'),
    ('не точнее, чем в случайные числа', 'nm-claim:C-130', 'не точнее, чем в случайные числа'),
    ('мощность мала', 'nm-claim:C-130', 'Мощность 0,23'),
    ('по 93 задачи из 101', CVO, 'оба решили 93 задачи из 101'),
    ('ошибка уверенности меньше на 0,11', 'zc-claim:C-131', 'Δ1 = −0,1106'),
    ('подтвердилось в одном тесте из двух', 'zc:experiments/2026-11-30_OCSHUF-01/REPORT-OCSHUF-01.md',
     '«больше» в одном тесте, «не решено» в другом'),
    ('«ИНВ-1 тогда ждёт отдельного слова»', 'zc:journal/CHAT_2026-12-10_e9007c53_part14.md', 'ИНВ-1 тогда ждёт отдельного слова'),
    ('вы ответили «10 € на CVO-01»', 'zc:journal/DECISIONS.md', '«готово, 10 € на CVO-01»'),
    ('Совет против одного рецензента** на старых черновиках Ноя: принят 10.12', 'zc:journal/DECISIONS.md', 'П. 3 принят'),
    ('«Да, в декабре»', 'file:reviewer/rounds/2027-01-02_MATH_1/step1.md', 'Да, в декабре'),
]

names = {'main|haiku': 'Haiku 5.5, первая сотня', 'rep|haiku': 'Haiku 5.5, вторая сотня',
         'main|opus': 'Opus 5.5, первая сотня', 'rep|opus': 'Opus 5.5, вторая сотня'}
NUMS = []
for g, name in names.items():
    k8 = G[g]['k']['8']
    NUMS.append(f"| {name} | {ru(G[g]['slope'])} | {ru(k8['promised'])} | {ru(k8['real'])} | {ru(k8['self_deception'][0], sign=True)} |")
sh = [G[g]['shift'] for g in names]
NUMS.append(f'сдвиг от {ru(max(sh), 3)} до {ru(min(sh), 3)}')
se = [G[g]['se_slope'] for g in names]
NUMS.append(f'с ошибкой {ru(min(se))}–{ru(max(se))}')
for k, w in ((2, 'при двух кандидатах'), (4, 'при четырёх'), (8, 'при восьми'), (64, 'при шестидесяти четырёх')):
    NUMS.append(f'{ru(kappa(k))} {w}')
a, b = ASK['rep|haiku'], ASK['main|haiku']
again = [ASK[g]['1+1']['self_deception'][0] for g in ('main|haiku', 'rep|haiku')]
assert {ru(x) for x in again} <= {'0,03', '0,04'}, again
NUMS.append(f"самообман Haiku {ru(b['1+0']['self_deception'][0])} → {ru(a['1+1']['self_deception'][0])}, "
            f"Opus {ru(ASK['rep|opus']['1+0']['self_deception'][0])} → {ru(ASK['rep|opus']['1+1']['self_deception'][0])}")
NUMS.append(f"Haiku {ru(b['1+0']['self_deception'][0])} → {ru(b['1+0 стянутая']['self_deception'][0])} и {ru(a['1+0 стянутая']['self_deception'][0])}")
NUMS.append(f"верный выбор {ru(b['1+0']['hit'][0])} → {ru(b['6+0']['hit'][0], 3)} и {ru(a['6+0']['hit'][0], 3)}")
br = [b['1+0']['brier'], a['1+0']['brier']]
assert all(x > 0.25 and ru(x) in ('0,30', '0,31') for x in br), br
NUMS.append('у Haiku Брайер 0,31, хуже, чем «пятьдесят на пятьдесят»')
assert round(0.9802 * 101) == 99 and round(0.3762 * 101) == 38
stop = json.loads((ROOT / 'experiments/2026-12-31_ONION-17B/stop.json').read_text(encoding='utf-8'))['программы'].values()
NUMS.append(f"показанные примеры сошлись {sum(x['открытых верно'] for x in stop)} из {sum(x['открытых'] for x in stop)}")
NUMS += ['99 из 101, самообман 0', 'Один проход — 38', 'проверка кодом: 99']
NUMS.append('за самый популярный план 64–66 % голосов, лучший он в 2–4 % задач')

work = json.loads((ROOT / 'docs/2027-01-02_course/work2.json').read_text(encoding='utf-8'))['share']
MON = ['2026-09', '2026-10', '2026-11', '2026-12']


def row(title, cells):
    return f'| {title} | ' + ' | '.join(cells) + ' |'


def pct(key):
    return [f'{work[m][key]:.0f} %' for m in MON]


COURSE_NUMS = [
    row('оценщик под отбором', pct('main_pct')),
    row('он же вместе с «головами вместе» и «согласием голов»', pct('main_and_heads_pct')),
    row('сторонние линии', pct('side_pct')),
    row('опытов об оценщике из всех начатых', [f"{work[m]['experiments_main']} из {work[m]['experiments_all']}" for m in MON]),
]
assert 2 <= work['2026-12']['lined'] / work['2026-11']['lined'] < 2.5          # «вдвое больше»
assert 3 <= work['2026-11']['main'] / work['2026-12']['main'] < 3.5            # «втрое меньше»
score = json.loads(git('gha_out/streams01_score/score.json'))['summary']
W = f"{score['in80']} раза из {score['cells']}, это {100 * score['in80'] / score['cells']:.0f} %"
NUMS.append(W)
COURSE_NUMS.append(W)
per_call = 4.7735 / 2382                                                        # CVO-01: траты / вызовы
assert '2382 вызов' in norm(git('experiments/2026-12-09_CVO-01/REPORT-CVO-01.md')) or 'Вызовов — 2382, траты — 4,7735 $' in source(CVO)
COURSE_NUMS.append(f'стоил {ru(per_call, 3)} доллара: 3200 ответов — {ru(3200 * per_call, 1)}')
lo, hi = 3200 * per_call + 200 * per_call, 3200 * per_call + 200 * 0.010
assert 6.5 <= lo and hi <= 8.5, (lo, hi)                                        # «7–8 долларов»
COURSE_NUMS.append('7–8 долларов на Haiku [прикидка]')

doc, course = norm(DOC), norm(COURSE)
bad = [f'НЕТ В ТЕКСТЕ: {p}' for p, _, _ in PLACES if norm(p) not in doc]
bad += [f'НЕТ В ИСТОЧНИКЕ {s}: {q}' for _, s, q in PLACES if norm(q) not in source(s)]
bad += [f'ЧИСЛО НЕ СОШЛОСЬ: {n}' for n in NUMS if norm(n) not in doc]
bad += [f'НЕТ В ТЕКСТЕ О КУРСЕ: {p}' for p, _, _ in COURSE_PLACES if norm(p) not in course]
bad += [f'НЕТ В ИСТОЧНИКЕ {s}: {q}' for _, s, q in COURSE_PLACES if norm(q) not in source(s)]
bad += [f'ЧИСЛО О КУРСЕ НЕ СОШЛОСЬ: {n}' for n in COURSE_NUMS if norm(n) not in course]
if '64–66 % голосов, лучший он в 2–4 % задач' not in source(JREP):
    bad.append('доля голосов: нет в отчёте JUDGE-00')
ids = set(re.findall(r'C-\d{3}', DOC))
bad += [f'нет в реестре: {i}' for i in sorted(ids) if i not in MINE]
print('\n'.join(bad))
print(f'основа: мест {len(PLACES)}, чисел {len(NUMS)}, утверждений {len(ids)}; курс: мест {len(COURSE_PLACES)}, '
      f'чисел {len(COURSE_NUMS)}; не сошлось {len(bad)}')
sys.exit(bool(bad))
