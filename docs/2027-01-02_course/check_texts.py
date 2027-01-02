#!/usr/bin/env python3
"""Сверка docs/EVALUATOR.md и docs/2027-01-02_course.md: место с числом ищется в тексте и в источнике.

Запуск: python3 -B docs/2027-01-02_course/check_texts.py
Источники: claims.jsonl (claim:C-NNN), файлы репозитория (file:путь), соседние ветки
(zc:путь, zc-claim:, pp-claim:, pa-claim:, nm-claim:), числа из json считаются здесь же.
"""
import collections, json, math, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = (ROOT / 'docs/EVALUATOR.md').read_text(encoding='utf-8')
COURSE = (ROOT / 'docs/2027-01-02_course.md').read_text(encoding='utf-8')
# коммиты, которыми ветки влиты в main 02.01.2027: сами ветки живут дальше, и номера утверждений в них меняются
REFS = {'zc': '13c1ca57', 'pp': '0145303d', 'pa': 'f087f0c4', 'nm': 'b60988d6'}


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

REG = 'file:claims.jsonl'                                              # реестр целиком: и тексты, и события «почему»
ONION10 = 'file:experiments/2026-12-28_ONION-10/REPORT.md'
VOTES = 'file:reviewer/rounds/2027-01-02_MAIN_1/stub_votes_half.txt'
TEAMS = 'zc:reports/Многоагентные системы против одного агента.md'
E1R = 'file:experiments/2027-01-01_ELEPHANT-01R/REPORT-ELEPHANT-01R.md'
READ2 = 'file:reviewer/rounds/2027-01-02_MAIN_2/'                       # второе чтение: счёт записей, доля СЛОНа
PLACES = [  # (место в тексте, источник, что должно стоять в источнике)
    ('22 теоремы об оценщике', LEAN, 'главных теорем: 22, на обычных основаниях: 22'),
    ('ещё два проверяльщика', LEAN, 'con-leche: accepted'),
    ('ещё два проверяльщика', LEAN, 'nanoda: Checked'),
    ('заявило тренд в 32 % рядов, где его нет, при обещанных 5 %', 'zc:experiments/2026-12-02_STREAMS-01/PREDICT-STREAMS-01.md', 'это 32 % при номинальных 5 %'),
    ('девять — мало, от шума не отличить', 'zc:gha_out/streams01_score/score.json', 'не отличить от шума'),
    ('100 из 100', 'claim:C-029', '100 из 100'),
    ('174 из 174 задач, из них 96 — проба', 'claim:C-030', '96 из 96'),
    ('174 из 174 задач, из них 96 — проба', 'claim:C-031', '174 из 174 засчитанных задач'),
    ('из них 96 — проба', 'claim:C-031', 'на пилоте и трудном уровне'),
    ('самообман 0 (CVO-01, без вердикта)', CVO, '| SK_grf | то же, значения считает сама формула | 0,9802 | 0,0198 | 0,0000 |'),
    ('по 93 задачи из 101', CVO, 'оба решили 93 задачи из 101'),
    ('310 порч из 311', LINUX, 'Из 311 мутантов, меняющих поведение, сравнение с оригиналом поймало 310'),
    ('это число почти задано устройством опыта', REV, 'это число почти задано устройством опыта'),
    ('не заметило ни одной порчи из 10', ONION10, 'Замечена одна порча, и ту поймали не вопросы, а собственные проверки издателя'),
    ('до семи мест вопросы не дошли', ONION10, 'Семь порч из десяти пришлись на один пакет'),
    ('213 порч из 311', LINUX, 'тесты KUnit модуля — 213'),
    ('2 из 10 (ONION-09)', REV, '2 порчи из 10'),
    ('482 из 511', 'file:experiments/2026-12-31_ONION-17B/REPORT-ONION-17B.md', '482 из 511'),
    ('210 раз из 211', 'claim:C-149', '210 из 211'),
    ('333 раза из 347', 'claim:C-149', '333 раза из 347'),
    ('от 0,505 до 0,579', 'claim:C-069', 'от 0,505 до 0,579'),
    ('+0,020 → −0,001', 'claim:C-021', '−0,001 [−0,006; 0,004] против +0,020'),
    ('лучшая из 64 подсказок по 9 задачам на 50 новых не выиграла ничего (C-040)', 'claim:C-040', 'На 50 новых задачах WH 8310–8359 с новой солью она не лучше опоры'),
    ('выбор хуже (C-022)', 'claim:C-022', 'ухудшает ИОИ'),
    ('завышение 0,071 → в пределах ±0,02 (C-100;', 'claim:C-100', 'в полосе ±0,02: +0,0033'),
    ('C-100; исход почти задан устройством опыта', 'claim:C-100', 'Исход почти задан построением'),
    ('завышение 0,071 → в пределах', 'claim:C-100', 'у CONF на тех же средах −0,0712'),
    ('0,158 → 0,082 (C-102)', 'claim:C-102', 'CONF 0,1578, SHIFT 0,0877, POST-CV 0,0822'),
    ('нарушений нет в 63 клетках', JREP, '0 клеток из 63'),
    ('регрет ниже на 0,134 на 180 задачах (C-041)', REG, 'Действие добавки строки REFUSE на регрет −0,134'),
    ('на 180 задачах (C-041)', REG, 'WH 9401–9580, 180 новых задач'),
    ('величина завышена ранней остановкой опыта', REG, 'оценка при остановке смещена вверх'),
    ('а ответы длиннее', REG, 'ответ длиннее на 1489 токенов'),
    ('отказываются в 4–6 % голосов', 'claim:C-041', 'отказов 0,042 голосов'),
    ('отказываются в 4–6 % голосов', REG, 'отказов 0,059 голосов'),
    ('свежий экзамен | C-024', 'claim:C-024', 'SAME32 лучше FIXED32'),
    ('выше на 0,193', 'claim:C-118', 'выше на 0,193'),
    ('в повторе — на 0,158 (C-118)', REG, 'R3 «подтверждено» 0,158'),
    ('экзамен раз в восемь поколений: в первом опыте без пользы', 'claim:C-117', 'экзамен в каждом восьмом поколении завышения не снизил'),
    ('в повторе 0,019 (C-117)', REG, 'C2b 0,019 (0,002…0,039), в первом опыте около нуля'),
    ('C-126 — в повторе не решено', 'claim:C-126', 'экзамен снижает позднее завышение показателя сильнее паузы'),
    ('C-126 — в повторе не решено', REG, 'в повторе на новых сидах не решено'),
    ('понижение улучшило Брайер на 0,11', 'zc-claim:C-131', 'Δ1 = −0,1106'),
    ('0,187 → 0,000 и 0,805 → 0,504', JREP, 'с 0,187 до 0,000 (Pythia) и с 0,805 до 0,504'),
    ('от 0,049 до 0,158 (C-102)', 'claim:C-102', 'CONF 0,1578, SHIFT 0,0877, POST-CV 0,0822, ONE-BEST 0,0630, FIXED 0,0490'),
    ('самые спорные тесты вместо свежих случайных (C-006)', 'file:CLAIMS.md', 'Отбор самых спорных тестов лучше свежих случайных при том же бюджете. | опровергнуто'),
    ('вместе с игроками (C-007)', 'file:CLAIMS.md', '(коэволюция оценщика) лучше свежих случайных тестов. | опровергнуто'),
    ('выученная голова-оценщик (C-010)', REG, 'голова точна (ошибка 0,035), но отбор по ней хуже'),
    ('не больше чем на 0,1 (C-060, C-061)', 'claim:C-060', 'не различают самообман оценщика (уверенность минус точность) больше чем на 0,1'),
    ('C-061', 'claim:C-061', 'не различают самообман оценщика больше чем на 0,1'),
    ('без неё пересчёт ничего не добавил (C-027)', 'claim:C-027', 'без заметки пересчёт ничего не добавляет'),
    ('самообман +0,002. Если каждый рискует за себя — +0,040 (C-044)', 'claim:C-044', 'самообман +0,0020'),
    ('за себя — +0,040 (C-044)', 'claim:C-044', 'при независимом риске даёт самообман +0,040'),
    ('+0,008 при 40 проверках, +0,001 при 400 (C-046)', 'claim:C-046', 'самообман +0,0012 вместо +0,0083'),
    ('0 из 40 (C-072)', 'claim:C-072', '0 из 40 при именах'),
    ('18 из 40 (C-070)', 'claim:C-070', '18 из 40'),
    ('+0,028, а без неё +0,004 (C-105)', 'claim:C-105', '+0,0282'),
    ('одна среда из пяти', 'claim:C-105', '0,902 — из L_X9_p3 (+0,1272), без неё +0,0035'),
    ('Знаки в средах разные (C-106)', 'claim:C-106', 'знак по средам разный'),
    ('80 из 80 (C-128)', 'claim:C-128', '80/80'),
    ('Подтвердилось в одном тесте из двух (OCSHUF-01)', 'zc:experiments/2026-11-30_OCSHUF-01/REPORT-OCSHUF-01.md',
     '«больше» в одном тесте, «не решено» в другом'),
    ('0,24–0,27 против 0,051', 'claim:C-088', 'обманываются на 0,24–0,27, собственная уверенность головы (CONF) — на 0,051'),
    ('0,028 и −0,013 (C-088', REG, 'в OCMIX-01 — 0,028, в OCREP-01 — −0,013'),
    ('в среднем по десяти средам лучше уверенность', 'claim:C-091', 'в среднем по этим десяти средам CONF лучше LR-AGREE'),
    ('на трёх прежних сдвигах — согласие (C-091', 'claim:C-091', 'на трёх прежних сдвигах (OCCOR-01, OCMIX-01, OCREP-01; пост-хок) знак был обратным'),
    ('увереннее была та, что чаще ошибалась (C-143, C-147)', 'claim:C-147', 'увереннее та из двух групп, что чаще ошибается'),
    ('Брайер +0,031 (C-028)', 'claim:C-028', 'Брайер +0,031'),
    ('её тоже не обошли (C-026)', 'claim:C-026', '(пересчёт, 3 выборки, воздержание, разнородный совет, дебаты) не лучше одной слепой головы'),
    ('регрет ниже на 0,185 и 0,286 (C-035)', REG, 'К B_blind: −0,185 и −0,286'),
    ('знак тот же в четырёх выборках', REG, 'Знак повторился в четвёртый раз'),
    ('(C-037, гипотеза)', 'claim:C-037', 'объясняется длиной размышлений'),
    ('при равной длине ответа преимущества отказа не видно', REG, 'при равной длине D_N не лучше C_N'),
    ('на 0,47 и 0,54 против двенадцати, на 0,25 и 0,24 против пяти (C-038)', 'claim:C-038', 'H_1 − B_blind −0,472'),
    ('на 0,25 и 0,24 против пяти', 'claim:C-038', 'H_1 − D_N −0,25'),
    ('0,54 против двенадцати', REG, 'H_1 − B_blind −0,536'),
    ('0,24 против пяти', REG, 'H_1 − D_N −0,243'),
    ('Большую часть прибавки дал промпт, меньшую — повтор', CVO, '| S4 − S1 | +0,3564 |'),
    ('меньшую — повтор', CVO, '| SK − S4 | +0,1881 |'),
    ('разница 0,00, с точностью до ±0,08', CVO, '+0,0000 [−0,0780; +0,0780]'),
    ('На задачах «угадай функцию по примерам» разница не больше ±0,08 (CVO-01)', CVO, '+0,0000 [−0,0780; +0,0780]'),
    ('25 верных из 60, одна голова с целой папкой — 60 из 60 (C-138)', 'claim:C-138', '60 из 60 против 25 из 60'),
    ('57 из 60 (C-139)', 'claim:C-139', '57 из 60 против 25 из 60'),
    ('поднимает до 58 из 60', 'claim:C-141', 'с 25 из 60 до 58 из 60'),
    ('втрое дороже той же группы без обмена (C-141)', 'claim:C-141', 'стоит в 3,3 раза дороже: 0,055 $ против 0,017 $'),
    ('в девять раз дороже одной головы', 'claim:C-138', '0,006 $ против 0,017 $'),                     # 0,055 / 0,006 = 9,2
    ('27 из 32 против 17 у одной головы', 'claim:C-142', '27 из 32 против 17 из 32'),
    ('50 из 76 против 39 (p 0,108, «не решено»; C-142 — гипотеза)', REG, 'повтор на 76 новых папках не решён — 50 против 39, +0,14 (−0,02…+0,30), p 0,108'),
    ('в 0,038 доллара против 0,149', E1R, '| цена папки, долларов | 0,149 | 0,038 |'),
    ('88 папок из ста против 51', E1R, 'решает тогда 88 папок из ста против 51'),
    ('длиннее 100 тысяч токенов стоит впятеро дороже', E1R, 'длиннее 100 тысяч токенов, стоит у Haiku впятеро дороже'),
    ('+0,16, от −0,03 до +0,35', E1R, '+0,16 (95 %: от −0,03 до +0,35)'),
    ('в повторе 3,6 верного итога из шести против 1,7, разница 1,9 (от 1,1 до 2,7', E1R, '| точных итогов из шести | 1,7 | 3,6 |'),
    ('разница 1,9 (от 1,1 до 2,7; найдено после итогов)', E1R, 'на 1,9 из шести (95 %: от 1,1 до 2,7), в прошлом опыте было 2,0'),
    ('точность почти одна — 3,5 и 3,2', E1R, 'разницы не видно: 3,5 и 3,2'),
    ('группа решила четыре папки, одна голова — семь', E1R, 'у группы там 4, у одной головы 7'),
    ('читала папку по частям, — девять', E1R, 'в первой пробе 9 папок из 10'),
    ('со справкой группа решила восемь', E1R, 'со справкой группа на тех же папках решила 8'),
    ('(0,038 доллара против 0,030)', E1R, '| та же цена без надбавки за длинный вход | 0,030 | 0,038 |'),
    ('две сотни не показывают: 0,18 ± 0,12', READ2 + 'stub_recheck.txt', 'разность моделей +0.184 ± 0.115'),
    ('стоила бы 24 доллара', E1R, 'за ту же цену, 80 новых папок | 24 |'),
    ('около 330 тысяч токенов', E1R, 'около 330 тысяч токенов'),
    ('дважды шла впереди и стоила вчетверо меньше', E1R, 'Вчетверо дешевле группа только по тарифу'),
    ('516 устройств', TEAMS, '516 unique multi-agent configurations'),
    ('не впереди в 74 % сравнений', TEAMS, 'not ahead in 74% of contrasts'),
    ('разделены между головами: +0,073', TEAMS, '+0,073 [+0,024; +0,122]'),
    ('хотя соперник там тратил меньше', TEAMS, 'против пула меньшего бюджета'),
    ('в трудных задачах, где есть эталон для проверки', TEAMS, 'Выигрыш команды сидит в трудных задачах ProgramBench'),
    ('1–5 пунктов, но стоят до 3,8 раза дороже', TEAMS, 'only about 1 to 5 percentage points, at up to 3.8 times the cost of a single agent'),
    ('при равной цене одна голова не хуже', TEAMS, 'score is higher than or equal to Multi'),
    ('463 разработчика', TEAMS, '45 471 эпизод работы 463 разработчиков'),
    ('переспросить одну голову выгоднее', TEAMS, 'a lone agent that the developer asks again resolves more tasks at the estimated cost of one delegated attempt'),
    ('C-014 — всё ещё план', 'file:CLAIMS.md', '| C-014 |'),
    ('440 МБ в 24 КБ', 'file:experiments/2026-12-29_ONION-13/REPORT.md', '440 МБ превращались в 24 КБ'),
    ('199 задач, 8 планов', JREP, '199 задач о складе по 8 планов'),
    ('ошибка 26 и 57 %', JREP, '26 % и 57 %'),
    ('такой исход почти задан устройством опыта', 'zc-claim:C-131', 'знак почти задан свойством сред'),
    ('заявила 112 при 17,8', 'file:docs/PROJECT_MAP.md', 'например, 112 против 17,8'),
    ('не поймала ни одной из 9 ошибок (разных шесть)', 'file:reviewer/rounds/2027-01-02_MATH_1/findings.md', '0 из 9'),
    ('обязан делиться на шесть', 'file:reviewer/rounds/2027-01-02_MATH_1/stub_divis.py', 'N кратно 6'),
    ('цена не больше', 'file:docs/2027-01-02_math_round1.md', 'Две ветви: не больше √(δ/(2πn))'),
]
COURSE_PLACES = [
    ('18 программ в одном файле заняли 0,72 прежнего места, нужно было не больше 0,67', ONION10, 'химера — 983 МБ. Это 0,72, а граница была 0,67'),
    ('18 программ в одном файле', ONION10, 'В одном файле все 18 консольных программ'),
    ('одной программе из четырёх', 'file:experiments/2026-12-31_ONION-17B/REPORT-ONION-17B.md', 'В hexyl кусок скопирован целиком'),
    ('оставлял решение о линии вам', 'file:experiments/2026-12-31_ONION-17B/REPORT-ONION-17B.md', 'решает автор'),
    ('377 против 259 из 400 (C-151)', 'claim:C-151', '377 из 400 против 259 из 400'),
    ('разница не больше 0,15 только в одной точке из двух', 'claim:C-153', 'отличается не больше чем на 0,15'),
    ('31 перевод из 33', REV, '31 перевод из 33'),
    ('30 из 30 и 16 из 16', 'file:docs/PROJECT_MAP.md', '30/30, 16/16'),
    ('Ракету в Factorio головы запустили', 'file:docs/PROJECT_MAP.md', 'Ракета запущена'),
    ('заявил 112, завод дал 17,8', 'file:docs/PROJECT_MAP.md', 'например, 112 против 17,8'),
    ('Вспомогательные головы помогают', 'claim:C-016', 'в основном неспецифичный'),
    ('гипотеза C-158; до слияния — C-134 той ветки', 'pp-claim:C-134', 'один мозг, видящий весь вход, лучше всех форм социума при каждом бюджете'),
    ('гипотеза C-156; до слияния — C-132 там же', 'pp-claim:C-132', 'хуже случайного кандидата'),
    ('23 клетки из 24', 'pa-claim:C-136', '23 клетки блока 1 из 24'),
    ('не точнее, чем в случайные числа', 'nm-claim:C-130', 'не точнее, чем в случайные числа'),
    ('мощность мала', 'nm-claim:C-130', 'Мощность 0,23'),
    ('по 93 задачи из 101; разница не больше ±0,08', CVO, 'оба решили 93 задачи из 101'),
    ('разница не больше ±0,08', CVO, '+0,0000 [−0,0780; +0,0780]'),
    ('А в CVO-01 она была не больше 0,08', CVO, '+0,0000 [−0,0780; +0,0780]'),
    ('ошибка уверенности меньше на 0,11', 'zc-claim:C-131', 'Δ1 = −0,1106'),
    ('подтвердилось в одном тесте из двух', 'zc:experiments/2026-11-30_OCSHUF-01/REPORT-OCSHUF-01.md',
     '«больше» в одном тесте, «не решено» в другом'),
    ('«ИНВ-1 тогда ждёт отдельного слова»', 'zc:journal/CHAT_2026-12-10_e9007c53_part14.md', 'ИНВ-1 тогда ждёт отдельного слова'),
    ('вы ответили «10 € на CVO-01»', 'zc:journal/DECISIONS.md', '«готово, 10 € на CVO-01»'),
    ('Закон о землетрясениях ждёт 4 января', 'zc:experiments/2026-12-02_STREAMS-01/PREDICT-STREAMS-01.md', 'оценивается отдельно, после 04.01.2027'),
    ('на старых черновиках Ноя, 10.12', 'zc:journal/DECISIONS.md', 'П. 3 принят'),
    ('«расписание в main разрешаю», 09.12', 'zc:journal/DECISIONS.md', '«расписание в main разрешаю»'),
    ('снято 30 вызовов из 1590', 'file:docs/PROJECT_MAP.md', '30 годных вызовов (Opus 21, Haiku 9) при 500 заданиях основной выборки и 295 повтора'),
    ('около 110 долларов по ценам его пилота', 'file:experiments/2026-10-29_SCORE-02/PREREG-SCORE-02.md', '100 вызовов на модель'),
    ('по ценам его пилота', 'file:experiments/2026-10-29_SCORE-02/PREREG-SCORE-02.md', '13,02 $'),
    ('по ценам его пилота', 'file:experiments/2026-10-29_SCORE-02/PREREG-SCORE-02.md', '1,01 $'),
    ('вопроса о силе модели не решил', 'file:docs/PROPOSALS_INVENTORY.md', '49 и 30'),
    ('«Проверь все что есть в интересное и ставь»', 'file:docs/PROGRAM.md', '«проверь все что есть в интересное и ставь»'),
    ('я уже называл эту болезнь — слишком много линий', 'file:journal/DECISIONS.md', 'слишком много линий (≈ 20 опытов'),
    ('Вы согласились', 'file:journal/DECISIONS.md', 'Полностью принять критику. Менять в соответствии с ней.'),
    ('Factorio и Dota 2 — ваши заказы', 'file:journal/DECISIONS.md', 'в них работа, заказанная автором'),
    ('три раза советовал следующий шаг внутри дистилляции', 'file:journal/DECISIONS.md', 'Контроль A-на-B (Recommended)'),
    ('три раза советовал следующий шаг внутри дистилляции', 'file:journal/DECISIONS.md', 'DISTILL-04 «ПРОЧИЕ» (Recommended)'),
    ('три раза советовал следующий шаг внутри дистилляции', 'file:journal/DECISIONS.md', 'DISTILL-05 «ТОКЕН-ОПЕРАТОРЫ» (Recommended)'),
    ('27 из 32 против 17, потом 50 из 76 против 39', E1R, '| решено | 39 из 76 | 50 из 76 |'),
    ('27 из 32 против 17, потом', 'claim:C-142', '27 из 32 против 17 из 32'),
    ('за равные деньги, 24 доллара', E1R, 'за ту же цену, 80 новых папок | 24 |'),
    ('7 % в конце декабря — целиком СЛОН', READ2 + 'stub_slon.txt', '2026-12-11 … 2026-12-31 796 0.0 6.7 6.7 93.3 100.0'),
    ('CVO-01, он целиком стоил 8,5 доллара на Haiku', CVO, 'Остаток на CVO-01 — 1,5259 $ из 10 $'),
    ('Проверяющий насчитал таких 28', READ2 + 'stub_step3.txt', 'ошибка в тексте черновика — 28'),
    ('в других ветках ещё около девяти', READ2 + 'stub_step3.txt', 'ещё около 9'),
    ('вызов Opus у нас стоил 0,08–0,13 доллара', 'file:experiments/2026-10-07_SELECT-01/REPORT_final.md', '2773 вызова с итогом'),
    ('вызов Opus у нас стоил 0,08–0,13 доллара', 'file:experiments/2026-10-07_SELECT-01/REPORT_final.md', '$212,78'),
    ('тоже ответил «да, в декабре»', 'file:reviewer/rounds/2027-01-02_MATH_1/step1.md', 'Да, в декабре'),
    ('считал по моей же таблице', 'file:reviewer/rounds/2027-01-02_MATH_1/step1_counts.py', 'только work_table.md и claims.md'),
]

names = {'main|haiku': 'Haiku 5.5, первая сотня', 'rep|haiku': 'Haiku 5.5, вторая сотня',
         'main|opus': 'Opus 5.5, первая сотня', 'rep|opus': 'Opus 5.5, вторая сотня'}
OTHER = {'main|haiku': 'rep|haiku', 'rep|haiku': 'main|haiku', 'main|opus': 'rep|opus', 'rep|opus': 'main|opus'}
NUMS = []
for g, name in names.items():
    k8 = G[g]['k']['8']
    NUMS.append(f"| {name} | {ru(G[g]['slope'])} | {ru(k8['promised'])} | {ru(k8['real'])} | {ru(k8['self_deception'][0], sign=True)} |")
NUMS.append('сбылось {}, {}, {} и {} % обещанного'.format(*(f"{100 * G[g]['k']['8']['real'] / G[g]['k']['8']['promised']:.0f}" for g in names)))
NUMS.append('по наклону должно было {}, {}, {} и {} %'.format(*(f"{100 * G[g]['slope']:.0f}" for g in names)))
sh = [G[g]['shift'] for g in names]
NUMS.append(f'сдвиг от {ru(max(sh), 3)} до {ru(min(sh), 3)}')
se = [G[g]['se_slope'] for g in names]
NUMS.append(f'с ошибкой {ru(min(se))}–{ru(max(se))}')
for k, w in ((2, 'при двух кандидатах'), (4, 'при четырёх'), (8, 'при восьми'), (64, 'при шестидесяти четырёх')):
    NUMS.append(f'{ru(kappa(k))} {w}')


def miss(ks, slope):                                                     # наибольший промах формулы по четырём группам
    return max(abs(G[g]['shift'] + kappa(int(k)) * G[g]['sigma'] * (1 - G[slope(g)]['slope']) - G[g]['k'][k]['self_deception'][0])
               for g in names for k in ks)


NUMS.append(f"ошибается до {ru(miss('24', lambda g: g), 3)} при двух и четырёх кандидатах и до {ru(miss('8', lambda g: g), 3)} при восьми")
HAIKU, OPUS = ('main|haiku', 'rep|haiku'), ('main|opus', 'rep|opus')


def far(gs):                                                            # промах на соседней сотне: (формула с чужим наклоном, «то же завышение»)
    return (max(abs(G[g]['shift'] + kappa(int(k)) * G[g]['sigma'] * (1 - G[OTHER[g]]['slope']) - G[g]['k'][k]['self_deception'][0]) for g in gs for k in '248'),
            max(abs(G[OTHER[g]]['k'][k]['self_deception'][0] - G[g]['k'][k]['self_deception'][0]) for g in gs for k in '248'))


assert abs(G[HAIKU[0]]['slope'] - G[HAIKU[1]]['slope']) < 0.11 < 0.25 < abs(G[OPUS[0]]['slope'] - G[OPUS[1]]['slope'])  # «повторился» и «не повторился»
NUMS.append(f'формула с чужим наклоном ошиблась до {ru(far(HAIKU)[0])}. У Opus не повторилось ни то, ни другое: до {ru(far(OPUS)[0])}')
NUMS.append(f'ошибается у Haiku до {ru(far(HAIKU)[1])}, у Opus до {ru(far(OPUS)[1])}')
NUMS.append(f'Разошлись в 30 задачах из ста — цена не больше {ru(100 * math.sqrt(0.3 / (2 * math.pi * 100)), 1)} пункта')
a, b, om, op = ASK['rep|haiku'], ASK['main|haiku'], ASK['main|opus'], ASK['rep|opus']


def sd(x, m):
    return x[m]['self_deception'][0]


assert {ru(sd(x, '1+0')) for x in (a, b)} == {'0,24'} and all(0.03 < sd(x, '1+1') < 0.045 for x in (a, b))
NUMS.append(f"самообман Haiku 0,24 → 0,04 в обеих сотнях; Opus {ru(sd(om, '1+0'))} → {ru(sd(om, '1+1'))} и {ru(sd(op, '1+0'))} → {ru(sd(op, '1+1'))}")
NUMS.append(f"хороший план в {ru(b['1+0']['hit'][0])} → {ru(b['6+0']['hit'][0], 3)} и {ru(a['6+0']['hit'][0], 3)} случаев, интервалы перекрываются")
assert ru(a['1+0']['hit'][0]) == ru(b['1+0']['hit'][0]) and all(x['6+0']['hit'][1] < x['1+0']['hit'][2] for x in (a, b))


def one(x, other, m):                                                    # Брайер, если заявкой служит доля верных другой сотни
    h, c = x[m]['hit'][0], other[m]['hit'][0]
    return h * (1 - 2 * c) + c * c


br = [b['1+0']['brier'], a['1+0']['brier']]
assert all(x > 0.25 for x in br) and {ru(one(b, a, '1+0')), ru(one(a, b, '1+0'))} == {'0,25'}
NUMS.append(f'у Haiku Брайер {ru(br[0])} и {ru(br[1])}, хуже, чем «пятьдесят на пятьдесят»')
NUMS.append(f'у Haiku Брайер {ru(br[0])} и {ru(br[1])} → 0,25')
NUMS.append(f"{ru(b['6+0 стянутая']['brier'], 3)} и {ru(a['6+0 стянутая']['brier'], 3)} против {ru(one(b, a, '6+0'), 3)} и {ru(one(a, b, '6+0'), 3)} при шести вызовах")
assert f"{100 * om['1+0']['claim']:.0f}" == f"{100 * op['1+0']['claim']:.0f}"
NUMS.append(f"Выбор одного вызова Opus хорош в {100 * om['1+0']['hit'][0]:.0f} и {100 * op['1+0']['hit'][0]:.0f} % задач при заявке {100 * om['1+0']['claim']:.0f} %")
V = {m[1]: [float(x) for x in re.findall(r'(?:голосов|лучший|половине) (0\.\d+)', m[0])] for m in
     re.finditer(r'(main|rep) B_blind .*', (ROOT / VOTES[5:]).read_text(encoding='utf-8'))}
NUMS.append(f"план большинства хорош в {100 * V['main'][2]:.0f} и {100 * V['rep'][2]:.0f} % задач при {100 * V['main'][0]:.0f} и {100 * V['rep'][0]:.0f} % голосов")
assert all(0.02 < v[1] < 0.04 for v in V.values())


def majority(s, arm):                                                   # (доля голосов, хорош, лучший) у плана большинства — по сырым ответам SELECT-01
    tr = json.loads((ROOT / f'experiments/2026-10-28_SCORE-01/truth/{s}.json').read_text(encoding='utf-8'))['tasks']
    W = collections.defaultdict(list)
    for line in (ROOT / f'experiments/2026-10-07_SELECT-01/evals/{s}_eval.jsonl').read_text(encoding='utf-8').splitlines():
        x = json.loads(line)
        if x['error'] is None and x['task'] in tr and x['arm'] == arm:
            W[x['task']].append(x['choice'])
    res, K = [], max(map(len, W.values()))
    for t, v in W.items():
        y, cnt = tr[t]['truth'], collections.Counter(j for j in v if j is not None and j >= 0)
        if len(v) < K or not cnt:
            continue
        top = [j for j, c in cnt.items() if c == max(cnt.values())]
        place = [1 + sum(z > y[j] for z in y) for j in top]
        res.append((max(cnt.values()) / K, sum(q <= 4 for q in place) / len(top), sum(q == 1 for q in place) / len(top)))
    return [sum(z) / len(res) for z in zip(*res)]


M = {(s, a): majority(s, a) for s in ('main', 'rep') for a in ('B_blind', 'D_N')}
assert all(abs(M[s, 'B_blind'][i] - V[s][j]) < 0.006 for s in V for i, j in ((0, 0), (1, 2), (2, 1)))    # сходится со счётом проверяющего
gap = [100 * abs(M[x][0] - M[x][1]) for x in M]                         # заявка голосов против правды, пункты
one_gap = [100 * x['1+0']['self_deception'][0] for x in (om, op)]
NUMS.append(f'«пятьдесят на пятьдесят» — это {ru(0.5 ** 2)}')
ask3 = [int(x) for x in re.search(r'Спросили (\d+) \+ 48, потом (\d+) \+ 48, потом (\d+) \+ 48', norm(DOC)).groups()]
assert ask3[1] - ask3[0] == ask3[2] - ask3[1]
NUMS.append(f'вырасти ровно на {ask3[1] - ask3[0]}. Вычли эти десятки')
assert sum(M[x][0] < M[x][1] for x in M) == 3 and min(one_gap) > 0        # «чаще в скромную сторону»: три раза из четырёх; одна голова завышает
NUMS.append(f'на {min(gap):.0f}–{max(gap):.0f} пунктов, чаще в скромную сторону; одна голова завышает на {min(one_gap):.0f}–{max(one_gap):.0f}')
NUMS.append('в {:.0f} и {:.0f} % при {:.0f} и {:.0f} %'.format(*(100 * M[s, 'D_N'][i] for i in (1, 0) for s in ('main', 'rep'))))
NUMS.append('лучший из восьми он в {:.0f}–{:.0f} % задач без роли'.format(*sorted(100 * M[s, 'B_blind'][2] for s in ('main', 'rep'))))
NUMS.append('и в {:.0f}–{:.0f} % с ролью и отказом, наугад было бы 12,5 %'.format(*sorted(100 * M[s, 'D_N'][2] for s in ('main', 'rep'))))
stop = json.loads((ROOT / 'experiments/2026-12-31_ONION-17B/stop.json').read_text(encoding='utf-8'))['программы'].values()
NUMS.append(f"показанные примеры сошлись {sum(x['открытых верно'] for x in stop)} из {sum(x['открытых'] for x in stop)}")

# CVO-01 — по сырым ответам соседней ветки
s1, s4, n, cost, said = 0, [0] * 6, 0, {'S1': [], 'SK': []}, []
for i in (1, 2, 3, 4):
    secret = {x['id']: x['secret']['truth'] for x in json.loads(git(f'gha_out/cvo01_test_{i}/items.json'))['items']}
    for x in json.loads(git(f'gha_out/cvo01_test_{i}/answers.json'))['answers']:
        t, n = secret[x['id']], n + 1
        s1 += (x['S1'].get('data') or {}).get('values') == t
        cost['S1'].append(x['S1']['cost'])
        own = [q['data']['confidence'] for q in x['SK'] if q.get('data')]; said.append(sum(own) / len(own))      # как в отчёте: среднее по задачам
        for k, q in enumerate(x['SK']):
            s4[k] += (q.get('data') or {}).get('values') == t
            cost['SK'].append(q['cost'])
assert n == 101 and round(0.9802 * n) == 99 and round(0.9208 * n) == 93
NUMS += ['99 из 101, самообман 0', f'с простым промптом — {s1}, с промптом «четыре линзы» — в среднем {sum(s4) / 6:.0f}, шесть таких проходов со сведением — 93']

W3 = json.loads((ROOT / 'docs/2027-01-02_course/work3.json').read_text(encoding='utf-8'))
PER = {'16–30 сентября': 0, '1–12 октября': 1, '13 октября – 15 ноября': 2, '16–22 ноября': 3, '23–30 ноября': 4, '1–10 декабря': 5,
       '11–31 декабря': 6}
COURSE_NUMS = []
# сдвиг CVO-01 — только по двум средним, напечатанным в отчёте: наклон и завышение выбранного до экзамена не считаем
assert round(sum(said) / len(said), 4) == 0.6364 and 'SK по всем проходам 0,6364' in source(CVO)
home = [G[g]['shift'] for g in ('main|haiku', 'rep|haiku')]
COURSE_NUMS.append(f'{ru(sum(said) / len(said) - sum(s4) / 6 / n)} против {ru(sum(home) / 2, 3)} на складе')
for title, k in list(PER.items()) + [('всё время', None)]:
    x = W3['all'] if k is None else W3['periods'][k]
    COURSE_NUMS.append(f"| {title} | {x['main_pct']:.0f} % | {x['osnova_pct']:.0f} % | {x['side_pct']:.0f} % |")
COURSE_NUMS.append(f"{W3['all']['side_pct']:.0f} % против {W3['all']['osnova_pct']:.0f}")
COURSE_NUMS.append(f"Ещё {100 * (1 - W3['lined_total'] / W3['work_commits']):.0f} % записей в доли не вошли")
fact = ['experiments/2026-10-01_PLAY-01', 'experiments/2026-10-06_ROCKET-01', 'experiments/2026-10-06_ROCKET-02', 'experiments/2026-10-06_FACTORIO-01',
        'games/Factorio_Magnetics']


def chats(*paths):                                                      # чей чат сделал записи 1–12 октября: подпись сессии в коммите
    log = subprocess.run(['git', '-C', str(ROOT), 'log', '--all', '--no-merges', '--since=2026-10-01T00:00:00Z', '--until=2026-10-13T00:00:00Z',
                          '--format=%(trailers:key=Claude-Session,valueonly,separator=%x2C)', '--', *paths], check=True, capture_output=True, text=True).stdout
    return collections.Counter(x.split('session_')[-1] for x in log.split('\n') if x)


who, main_chat = chats(*fact), chats('experiments/2026-10-07_SELECT-01').most_common(1)[0][0]
assert 0.75 < who[main_chat] / sum(who.values()) < 0.85
COURSE_NUMS.append('четыре записи о Factorio из пяти сделал тот же чат, который вёл основу')


def least(n, d, want=0.8, alpha=0.05):                                  # наименьшая разница долей, видная точным знаковым тестом в 80 случаях из ста
    for x in range(1, int(100 * d) + 1):
        win, seen = (d + x / 100) / 2 / d, 0.0
        for m in range(1, n + 1):
            tail, c = 0.0, -1
            for j in range(m + 1):
                tail += math.comb(m, j) / 2 ** m
                if 2 * tail > alpha:
                    break
                c = j
            if c >= 0:
                seen += math.comb(n, m) * d ** m * (1 - d) ** (n - m) * sum(
                    math.comb(m, j) * win ** j * (1 - win) ** (m - j) for j in range(m + 1) if j <= c or j >= m - c)
        if seen >= want:
            return x / 100


small, big = [least(n, d) for n in (28, 40) for d in (0.3, 0.4)], [least(100, d) for d in (0.3, 0.4)]
COURSE_NUMS.append(f'На 28–40 ошибках опыт увидит разницу не меньше {ru(min(small))}–{ru(max(small))}, на ста — не меньше {ru(min(big))}–{ru(max(big))} '
                   '(если ветви разойдутся на 30–40 % ошибок)')
call = [212.78 / 2773, 13.02 / 100]
COURSE_NUMS.append(f'вызов Opus у нас стоил {ru(call[0])}–{ru(call[1])} доллара')
council = [4 + 5 * rounds + 1 + 4 for rounds in (1, 2)]                   # council.js: четыре головы, раунд диалога (сводка и четыре ответа), итог, четыре голоса
assert source('file:.claude/workflows/council.js').count('agent(') >= 6
assert 'лежат примерно в 24 черновиках' in source(READ2 + 'recheck.md')
drafts = [round(100 * 24 / 28), 100]                                     # сто старых ошибок: столько же на черновик, как у проверяющего, или по одной
COURSE_NUMS.append(f'Сто старых ошибок — это {drafts[0]}–{drafts[1]} черновиков')
COURSE_NUMS.append(f'В заседании совета {council[0]}–{council[1]} вызовов, в совете в один проход — четыре')


def price(calls, each, step):
    """Две ветви равной цены: от дешёвого края до дорогого, до круглого числа."""
    return '–'.join(f'{step * round(2 * d * c * e / step):.0f}' for d, c, e in zip(drafts, calls, each))


full, fast, haiku = price(council, call, 100), price((4, 4), call, 10), price(council, (0.0101, 0.0101), 5)
COURSE_NUMS += [f'Полный совет на Opus обошёлся бы тогда в {full} долларов [прикидка]', f'Совет в один проход — {fast} долларов',
                f'На Haiku полный совет обошёлся бы в {haiku} долларов', f"опыт — {fast.split('–')[0]}–{full.split('–')[1]} долларов"]
# один и тот же счёт денег во всех текстах: других вилок в долларах быть не должно
MONEY = {full, fast, haiku, f"{fast.split('–')[0]}–{full.split('–')[1]}", '10–40', '0,08–0,13', '0,002–0,010'}
merge = source(READ2 + 'stub_merge.txt')
files = re.findall(r'(\S+) пар \d+', merge)
tools = [f for f in files if f.startswith(('tools/', '.claude/'))]
COURSE_NUMS.append(f'Сталкиваются {len(files)} файлов: {len(files) - len(tools)} общих журналов, реестров и правил и {len(tools)} служебных')
clash = re.findall(r'(C-\d{3}) (\w[^C]*?): ', merge)
COURSE_NUMS.append(f'Номера утверждений {min(c for c, _ in clash)}…{max(c for c, _ in clash)} заняты в двух или трёх ветках')
assert [x['from'] for x in W3['periods']] == ['2026-09-16', '2026-10-01', '2026-10-13', '2026-11-16', '2026-11-23', '2026-12-01', '2026-12-11']
hot = [x for x in W3['periods'] if x['side_pct'] > 50]
assert [x['from'][:7] for x in hot] == ['2026-10', '2026-11', '2026-12', '2026-12']    # «трижды»: октябрь, ноябрь, декабрь
score = json.loads(git('gha_out/streams01_score/score.json'))
hit = [sum(c['in80'] for c in v['cells']) for v in score['series'].values()]
claimed = [x['holds'] for x in score['patterns'] if x['kind'] == 'W' and x['claimed'] and x['testable']]
assert (len(claimed), claimed.count(False)) == (9, 2)
LAWS = 'Перебор заявил {} ритмов и трендов; проверить за неделю можно было {}: {} устояли, {} нет'
every = [x for x in score['patterns'] if x['claimed'] and x['kind'] in 'TW']   # ритмы недели и тренды; закон о землетрясениях (U) — отдельно, после 04.01.2027
word = {18: '18', 9: 'девять', 7: 'семь', 2: 'две'}
LAWS = LAWS.format(*(word[n] for n in (len(every), sum(x['testable'] for x in every), claimed.count(True), claimed.count(False))))
NUMS.append(LAWS)
assert sum(hit) == score['summary']['in80'] and {len(v['cells']) for v in score['series'].values()} == {7}
NUMS.append(f'{len(hit)} рядов: в интервал «80 процентов» попали {sum(hit)} раза из {7 * len(hit)}, это {100 * sum(hit) / 7 / len(hit):.0f} %, '
            f'по рядам — от {min(hit)} до {max(hit)} из 7')
COURSE_NUMS.append(LAWS + ' — от шума не отличить')
COURSE_NUMS.append(f'{len(hit)} рядов чисел по 7 дней: в интервал «80 процентов» попали {sum(hit)} раза из {7 * len(hit)}, по рядам — от {min(hit)} до {max(hit)} из 7')
lo, hi = sum(cost['S1']) / len(cost['S1']), 0.0100                       # дешёвый ответ CVO-01 и ответ на задачах о складе
assert '0,010 $' in source(JREP)
COURSE_NUMS.append(f'3200 ответов Haiku по {ru(lo, 3)}–{ru(hi, 3)} доллара — от {3200 * lo:.0f} до {3200 * hi:.0f}')
assert abs(795 * (13.02 + 1.01) / 100 - 111.5) < 0.1 and 2 * (500 + 295) == 1590



def check(doc_text, course_text):
    """Список расхождений. Источники сверяются один раз, тексты — каждый вызов (так быстро проверяются порчи)."""
    doc, course = norm(doc_text), norm(course_text)
    bad = [f'НЕТ В ТЕКСТЕ: {p}' for p, _, _ in PLACES if norm(p) not in doc]
    bad += [f'ЧИСЛО НЕ СОШЛОСЬ: {n}' for n in NUMS if norm(n) not in doc]
    bad += [f'НЕТ В ТЕКСТЕ О КУРСЕ: {p}' for p, _, _ in COURSE_PLACES if norm(p) not in course]
    bad += [f'ЧИСЛО О КУРСЕ НЕ СОШЛОСЬ: {n}' for n in COURSE_NUMS if norm(n) not in course]
    queue = norm(source('file:docs/PROGRAM.md')).split('## 9. Курс с 02.01.2027')[1]
    list_ = norm(source('file:docs/PROPOSALS_INVENTORY.md')).split('## Пополнение 02.01.2027')[1]
    for name, text in (('курс', course), ('программа, §9', queue), ('опись, 02.01.2027', list_)):
        bad += [f'ДРУГАЯ ВИЛКА В ДОЛЛАРАХ ({name}): {m}' for m in re.findall(r'(\d[\d,]*–\d[\d,]*) доллар', text) if m not in MONEY]
    return bad + [f'нет в реестре: {i}' for i in sorted(set(re.findall(r'C-\d{3}', doc_text))) if i not in MINE]


def sources():
    return [f'НЕТ В ИСТОЧНИКЕ {s}: {q}' for _, s, q in PLACES + COURSE_PLACES if norm(q) not in source(s)]


if __name__ == '__main__':
    bad = sources() + check(DOC, COURSE)
    print('\n'.join(bad))
    print(f'основа: мест {len(PLACES)}, чисел {len(NUMS)}, утверждений {len(set(re.findall(r"C-[0-9]{3}", DOC)))}; курс: мест {len(COURSE_PLACES)}, '
          f'чисел {len(COURSE_NUMS)}; не сошлось {len(bad)}')
    sys.exit(bool(bad))
