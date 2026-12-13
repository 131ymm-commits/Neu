# Многоагентные системы против одного агента при равном бюджете: препринты 05.11–10.12.2026

Дата поиска: 2026-12-10. Окно: первая версия (или релевантная версия) с 2026-11-05 по 2026-12-10 включительно.

**Правила записи.** Даты — из export.arxiv.org (поле `published` или версия, которая указана). Статусы чтения — только четыре слова: «полный текст», «аннотация», «сниппет», «по памяти». Для «полный текст» указано, какие разделы читались: работа длинная, читались выборочно. Числа — дословно, с местом (таблица, раздел, абстракт). Вычисленных разниц нет. Вес опоры (`tools/support_bits.py`) не назначался.

**Что не делалось.** Semantic Scholar, OpenReview, ACL Anthology не запрашивались напрямую (то же ограничение, что в прошлой записке `crowds_councils.md`). Полный текст сайта Anthropic не получен (см. раздел «Гипотеза Антропика»). the-decoder.com не открылся: в сети сессии этот домен не разрешён (ENOTFOUND).

---

## Главный вывод

1. **В окне есть 5 работ с сопоставимым по бюджету сравнением** (PACE, Lyu et al. по программированию, Fortuna & Bertalanič по оценкам Ферми, Amazon-оценка архитектур по SOP, AIEMH-теорема). Все пять не одного типа: PACE — мета-анализ и контролируемый эксперимент; Lyu et al. — сравнение при равном времени и равной стоимости; Fortuna & Bertalanič — декомпозиция ошибки с контролем «пересмотр без соседей»; Amazon — без выравнивания бюджета, только с множителями; AIEMH — теорема с допущением об отсутствии арбитража.
2. **Общий знак в окне — против многоагентности при равной стоимости.** PACE: на MMLU-Pro (n = 250) дебаты при равных токенах не обгоняют self-consistency. Lyu et al.: при равной стоимости одиночный агент не хуже или лучше команды субагентов. Fortuna & Bertalanič: дебаты не меняют ошибку по пунктам, а тот же выигрыш даёт пересмотр одним агентом без соседей.
3. **Есть и исключения, и их нельзя отбросить.** PACE: при распределённых данных (split evidence) дебаты с разделённым обзором превосходят «пул» независимых агентов, которые видят те же части (+0.073, [+0.024, +0.122], Holm p = 0.007; авторы называют это верхней оценкой против пула с меньшим бюджетом). Lyu et al.: на жёстких задачах ProgramBench субагенты дают больше. Amazon SOP: лучшая оркестрация (v2) значимо выше базы (74.4% против 65.6%, p = 0.008), но самая дорогая (4.7× токенов).
4. **Гипотеза пользователя («Антропик тоже отказывается от большого количества агентов») не подтверждена первичным документом.** Есть вторичные пересказы и посты 2026 года; первичного текста не найдено. Версии 2025 года (research system) говорят о противоположном. См. раздел «Гипотеза Антропика».

---

## Таблица 1. Работы в окне с сопоставимым бюджетом (или близко к нему)

| arXiv | Дата (API) | Задача и модели | Определение бюджета | Оба плеча (числа дословно) | Где | Статус чтения |
|---|---|---|---|---|---|---|
| [2611.17610](https://arxiv.org/abs/2611.17610) PACE (Mohammadabadi, 1 автор) | v1 2026-11-13; v2 2026-11-22 | Мета-анализ 9 исследований, 516 конфигураций МАС. Контроль: llama3.1:8b (open-weight), MMLU-Pro, n = 250; Hidden Profile, n = 200 | Измеренные токены; «фронтир» self-consistency при том же числе токенов; PACE-правило: зачёт только против базы с не меньшими ресурсами | Абстракт: «Against sampled or budget-matched baselines the mean difference is −0.042; all eight Category B/C study means are negative and the one Category D study is positive». Абстракт: «debate −0.015» (MMLU-Pro). Табл. 3 (H1): дебаты против фронтира «−0.015 [−0.065, +0.035], n = 250»; H4: MoA «−0.072 [−0.118, −0.028]». H2 (Hidden Profile): «+0.073 [+0.024, +0.122], n = 200, Holm-adjusted p = 0.007». §5.2: «vanilla debate (S4, accuracy 0.567 at 19,571 tokens) … matched self-consistency frontier (0.581) … 13,982 tokens». Табл. B.9: «All primary contrasts (Cat. A & B/C) … 474 −0.042 … 74.3%». Сноска Табл. B.9: «In Category D (Wunderlich et al., N = 1,000), Debate scores +0.013 and Mixture-of-Agents (MoA) scores +0.027 against 10-sample self-consistency.» | Абстракт; §1; §5.1–5.2 и Табл. 3; Табл. B.9 и сноска; конец §6 (заключение) | «полный текст» (выборочно: абстракт, §1, §5, Табл. 3, Табл. B.9, приложения по поиску; разбор §5.5 и приложение F не читал) |
| [2611.33893](https://arxiv.org/abs/2611.33893) Lyu, Yin, Zhang (UIUC, 3 авт.) | v1 2026-11-25 (дата API) | Репозиторий по спецификации: NL2Repo (30 задач) и ProgramBench (30 задач). Модели GPT-5.6 Sol, GPT-6 Sol, GPT-6.1 Sol; реплика Opus 5.5 в Claude Code | Два уравнения: равное **время** и равная **стоимость** (list price, USD); отдельно — «Single» против «Multi (Same Subagent)» | Абстракт: «parallel subagents raise the share of hidden tests passed by only about 1 to 5 percentage points, at up to 3.8 times the cost of a single agent». §3 (RQ1): «The gain is about 1 to 5 points … at 2.6 to 3.8 times the cost … At equal cost, Single's score is higher than or equal to Multi's». Табл. 4 (ProgramBench, GPT-5.6 Sol): Single final 76.2 при $5.69; Multi 77.4 при $18.32. Табл. 4 (GPT-6.1 Sol): Single 79.5 при $5.50; Multi 84.2 при $14.30. Табл. 3 (NL2Repo): Single 67.7 при $3.02; Multi (Same) 70.6 при $11.56. Текст §3: «Multi (Same Subagent) does not lead Single until it has spent about four times Single's mean cost». Табл. 5: Single-Probe «6.7 points higher than Single … compared with 8.8 points for Multi» (GPT-5.6 Sol) | Абстракт; §3 (RQ1, равное время и стоимость); Табл. 3–5; §4 (RQ2) | «полный текст» (выборочно: абстракт, введение, §3, §4, Табл. 3–5, выводы; §5 RQ3 читал по заголовкам) |
| [2611.16315](https://arxiv.org/abs/2611.16315) Fortuna, Bertalanič (Ljubljana, 2 авт.) | v1 2026-11-12 | Оценки Ферми, 15 open-weight моделей (3B–72B), 2.51 млн ответов; realFP, SciOly, Guesstimate. Команда из N = 5 и 30; дебаты 3 раунда; «пересмотр без соседей» (self-revision) | Одинаковое число генераций (3 раунда) для дебатов и для пересмотра; дебаты «at fifteen times the generation cost» (по тексту) | Абстракт: «Teams of thirty therefore reduce a single agent's error by a median 1.7% (at most 5.4%), whereas draws that were also unbiased on each item would reduce it by 74–79%». Абстракт: «Three rounds of debate reduce within-team dispersion by 93% and leave the item-level component unchanged; revision without peers attains the same small gain». §6 (RQ3): «debate … changes the item-level component by a median −0.9%». Приложение F: «Team error falls from 2.281 OOM for one agent to 2.251 for five aggregated agents and 2.233 after debate, a total of 2.1% at fifteen times the generation cost». Раздел «Revision without peers»: «at round 3 the difference, +0.008 [−0.002, +0.017], favours self-revision without excluding zero» | Абстракт; §RQ1–RQ4 (с. 2–3); раздел «Revision without peers»; Приложение E–F | «полный текст» (выборочно: абстракт, введение, RQ-список, раздел о пересмотре, Приложения E–F по выдержкам) |
| [2611.12953](https://arxiv.org/abs/2611.12953) Nandi и др. (Amazon, 14 авт.) | v1 2026-11-07 | 13 корпоративных SOP, 8 «рук» (архитектурных вариантов): функциональный вызов (FC, одиночный агент), skill-агент, оркестрация v1/v2, «рой» (swarm) и др. Модели в тексте не выписаны (не проверил) | **Не выравнен**: множители токенов и латентности относительно FC (Табл. 2, колонка «Tokens/task (×)») | Табл. 2 (макро): FC 67.4 (24.9k токенов, 1.0×); Orchestration-v1 58.2 (35.8k, 1.4×); Swarm-descriptive 70.4 (47.3k, 1.9×); Swarm-none 65.4 (52.8k, 2.1×); CSE-low 59.8 (58.5k, 2.4×); Swarm-full 70.5 (67.2k, 2.7×); CSE-high 73.1 (74.0k, 3.0×); Orchestration-v2 75.6 (117.3k, 4.7×). §4.2: «The function-calling baseline beats orchestration-v1 on 9 of 13 SOPs». §4.2/Выводы: «Orchestration-v2 is the one significant exception (74.4% versus 65.6%; odds ratio 1.78, p = 0.008), yet also the most token-expensive arm» | Табл. 2–3; §4.2; §4.4; Выводы | «полный текст» (выборочно: абстракт, Табл. 2, §4.2, §4.4, Выводы) |
| [2612.09314](https://arxiv.org/abs/2612.09314) (1 автор) | 2026-12-06 | Полевой тест: 45 471 эпизод работы 463 разработчиков с агентом-кодером, который может делегировать субагентам. Вердикт — следующее сообщение разработчика | «Равный бюджет» (equal-budget ladder): сравнение с теми же агентами, работающими по отдельности; контроль по времени, шагам и токенам | Аннотация: «Delegated episodes draw about a fifth fewer failure reports than comparable solo episodes. The gap holds … among episodes of similar time, steps or tokens». Аннотация: «a lone agent that the developer asks again resolves more tasks at the estimated cost of one delegated attempt» | Аннотация | «аннотация» |
| [2612.11677](https://arxiv.org/abs/2612.11677) Goel, Jagadeesan, Kearns, Pi, Roth (5 авт.) | v1 2026-12-07 | Теорема (AIEMH) и эмпирика снимков коммерческих моделей (по прошлой записке, в этой сессии не проверено) | При фиксированном бюджете на запрос: ансамбли (голосование, маршрутизация, выбор с верификатором) | Аннотация: «at any snapshot in time, simple ensembling methods that respect a given per-query inference budget should yield little improvement over the single-model cost--performance frontier at that budget». Аннотация: «selection with a reliable verifier or judge forces high rates of systemic failure in which all models err on nearly the same queries» | Аннотация | «аннотация» (текст прошлой записки — «полный текст (частично)», в этой сессии не перепроверено) |
| [2611.34327](https://arxiv.org/abs/2611.34327) MeterRouter (Xu и др., 7 авт.) | v1 2026-11-25; v2 2026-11-26 | Маршрутизатор МАС под бюджет на запрос; 5 бенчмарков (Omni-Math-2, MMLU-Pro, MuSR, BBEH, MBPP+); пул: MiniMax-M3, gpt-oss-120b, gpt-oss-20b | Цена на запрос, $ ×10⁻³; **не выравнивание одиночного агента** | Введение (посылка, без сравнения с бюджетом): «Multi-agent systems (MAS) … outperform single-agent systems, but inter-agent communication incurs substantial token overhead». Табл. 1, gpt-oss-120b: CoT — Acc 62.98, cost 1.84; Chain — Acc 59.28, cost 3.65; Tree — Acc 59.61, cost 4.30. Табл. 1, MiniMax-M3: CoT — Acc 53.78, cost 2.61; Chain — Acc 62.32, cost 12.68. Аннотация: «at 82% lower cost than the strongest MAS router» (сравнение с другим маршрутизатором) | Аннотация; введение; Табл. 1 | «полный текст» (выборочно: аннотация, введение, Табл. 1 строки CoT, Chain, Tree; без разбора методов) |
| [2611.26663](https://arxiv.org/abs/2611.26663) (2 авт.) | 2026-11-19 | Человеко-ИИ мозговой штурм, N = 168; один или два ИИ-партнёра | Бюджет не задан (человек-человек как референс) | Аннотация: «Two-AI rooms posted more ideas to the shared board, but human-authored ideas dropped substantially». Аннотация: «single-agent results do not generalize to multi-agent teams» | Аннотация | «аннотация» |
| [2612.05071](https://arxiv.org/abs/2612.05071) (3 авт.) | 2026-12-03 | Эмпирика 443 открытых систем на LangGraph: архитектура по коду против заявленной | Не бюджет: аудит реализаций | Аннотация: «67.3% of systems are fixed workflows or single-agent applications, while 40.7% of systems making architectural claims overstate their agent multiplicity» | Аннотация | «аннотация» |

**Сноска про «равный бюджет» у AIEMH.** Теорема верна при выполнении допущения об отсутствии арбитража. Эмпирических чисел по задачам Neu эта работа не даёт (см. прошлую записку).

---

## Таблица 2. Работы в окне без сопоставимого бюджета, только заголовок или не прочитаны

| arXiv | Дата (API) | Что по заголовку или аннотации | Статус | Связь с вопросами |
|---|---|---|---|---|
| [2611.09162](https://arxiv.org/abs/2611.09162) | 2026-11-06 | «Rethinking Requirement-to-Code Traceability Through Single-Agent and Multi-Agent Approaches» (4 авт.) | сниппет (заголовок из API; текст не читал) | Одно- и многоагентные подходы в одной задаче: проверить бюджет |
| [2611.22245](https://arxiv.org/abs/2611.22245) | v2 2026-11-18 | «Multi-Agent Memory Inconsistency: Where Factual Conflicts Disappear in LLM Agents» (12 авт.) | сниппет (заголовок) | Ошибки при передаче памяти между агентами — механизм потерь |
| [2611.14780](https://arxiv.org/abs/2611.14780) | v2 2026-11-29 (v1 2026-11-10) | «RE-PRESENT: Evidence Triangulation … for Efficient LLM Ensemble Inference» (10 авт.) | сниппет (заголовок) | Ансамбль LLM, эффективность — возможный matched-budget |
| [2611.15754](https://arxiv.org/abs/2611.15754) | 2026-11-11 | «MULTILOOP: Evolving Multi-Agent Harnesses for Complex Information-Seeking Tasks» (7 авт.) | сниппет (заголовок) | Эволюция обвязок МАС; сравнение с одиночным агентом не проверено |
| [2612.09438](https://arxiv.org/abs/2612.09438) | 2026-12-06 | «Forensic Localization in LLM Multi-Agent Systems» (5 авт.) | сниппет (заголовок) | Локализация ошибок в МАС: failure analysis |
| [2612.13974](https://arxiv.org/abs/2612.13974) | 2026-12-08 | «Choosing the Second Check: Provenance-Guided Verification for AI Agents» (4 авт.) | сниппет (заголовок) | Вторая проверка вместо голосования |
| [2611.11266](https://arxiv.org/abs/2611.11266) | v2 2026-12-03 (v1 2026-11-08) | «ErosionBench: Probing Alignment Decay in Enterprise Multi-Agent Systems» (7 авт.) | сниппет (заголовок) | Деградация согласованности в многоагентных системах |
| [2611.03600](https://arxiv.org/abs/2611.03600) | 2026-11-02 | «Four Bridges: Measuring Deception Propensity in a Multi-Agent Game» (7 авт.) | вне окна (дата 2026-11-02) | Не в окне; не разобрано |
| 2611.13161 (без ссылки в записке) | 2026-11-09 | «Cognitive Multi-Agent Search and Rescue …» — робототехника | сниппет (заголовок из выдачи arXiv) | Не относится (робототехника) |

Также в выдаче arXiv по запросу «multi-agent … single» окна попали работы без отношения к LLM-бюджетам (физика, робототехника, многоагентное обучение с подкреплением). Их не перечисляю.

---

## Q1. Какие работы в окне сравнивают МАС с одним агентом при равном бюджете?

### Takeaway
В окне найдено пять работ с сопоставимым бюджетом. Четыре из них (PACE, Lyu et al., Fortuna & Bertalanič, AIEMH) дают результаты против одного агента или против «пула» выборок. Самое строгое выравнивание — у Lyu et al. (равные время и стоимость) и у PACE (равные токены). Amazon (2611.12953) выравнивания не делает.

### Cited Findings
- PACE: против баз с сопоставимым бюджетом средняя разница −0.042; у всех восьми исследований категорий B/C средние отрицательны, у одного исследования категории D — положительная — [PACE, абстракт](https://arxiv.org/abs/2611.17610).
- PACE, контролируемый эксперимент: дебаты против фронтира self-consistency при равных токенах −0.015 [−0.065, +0.035], n = 250; MoA −0.072 [−0.118, −0.028] — [PACE, Табл. 3](https://arxiv.org/abs/2611.17610).
- PACE: при разделённых данных split-view debate +0.073 [+0.024, +0.122], n = 200, Holm p = 0.007 против фронтира независимых агентов с теми же видами; авторы: «an upper bound against a lower-budget pool» — [PACE, §5.2](https://arxiv.org/abs/2611.17610).
- Lyu et al.: «The gain is about 1 to 5 points across model generations and benchmarks, at 2.6 to 3.8 times the cost of a single agent. At equal cost, Single's score is higher than or equal to Multi's» — [Lyu et al., §3 RQ1](https://arxiv.org/abs/2611.33893).
- Lyu et al., Табл. 4, ProgramBench, GPT-5.6 Sol: Single 76.2 при $5.69; Multi 77.4 при $18.32 — [Lyu et al., Табл. 4](https://arxiv.org/abs/2611.33893).
- Fortuna & Bertalanič: «Teams of thirty … reduce a single agent's error by a median 1.7% (at most 5.4%)»; «Three rounds of debate reduce within-team dispersion by 93% and leave the item-level component unchanged; revision without peers attains the same small gain» — [Fortuna & Bertalanič, абстракт](https://arxiv.org/abs/2611.16315).
- Amazon SOP: «There is no universal best architecture: the right choice is SOP-dependent» — [Nandi et al., Выводы](https://arxiv.org/abs/2611.12953); Табл. 2: FC 67.4 (24.9k токенов) против Orchestration-v2 75.6 (117.3k, 4.7×) — там же, Табл. 2.
- 2612.09314 (полевой тест): «a lone agent that the developer asks again resolves more tasks at the estimated cost of one delegated attempt» — [аннотация](https://arxiv.org/abs/2612.09314).

### Inferences
- Сравнения с одинаковыми токенами (PACE) и с одинаковой стоимостью (Lyu et al.) в окне дают один знак: одиночный агент или пул выборок не хуже команды. Исключение — распределённые данные (PACE H2).
- Amazon и MeterRouter не годятся как доказательство в ту или другую сторону: в первом бюджет не выравнен, во втором сравнение идёт по стоимости на запрос и по модели, а знак разницы между CoT и Chain меняется от модели к модели (строки Табл. 1).

### Gaps
- Полного текста 2612.09314 (полевой тест) нет: только аннотация. Что такое «equal-budget ladder» по методу, неизвестно.
- Полного текста AIEMH (2612.11677) в этой сессии нет.
- Модели и бюджеты Amazon SOP в прочитанном не выписаны.

---

## Q2. На каких типах задач МАС выигрывает и где проигрывает?

### Takeaway
МАС выигрывает там, где данные распределены между агентами (PACE H2), на жёстких задачах с проверкой по эталону (Lyu et al., ProgramBench hard), и там, где архитектура подобрана под SOP (Amazon v2). Проигрывает на задачах с общим контекстом и на задачах, где самопроверка одного агента достаточна.

### Cited Findings
- PACE, Hidden Profile: split-view debate выше пула с меньшим бюджетом, но ниже «placebo» и случайного угадывания из четырёх вариантов: «trails content-mismatched placebo and four-choice chance» — [PACE, абстракт](https://arxiv.org/abs/2611.17610).
- PACE: «With shared evidence communication adds no information (Proposition 3.1)» — [PACE, §6](https://arxiv.org/abs/2611.17610).
- PACE: кандидаты для положительного возврата координации — «Split evidence, an external verifier that filters changes, and models that make different errors» — там же, §6, с оговоркой «not effects established by this corpus».
- Lyu et al.: «On ProgramBench, the gain is concentrated on hard tasks. On NL2Repo, it is not» — [Lyu et al., §3](https://arxiv.org/abs/2611.33893). В Таблице 3 NL2Repo: Multi (Same) на 5 минутах 47.2 против Single 16.9 — раннее преимущество, но «Multi does not lead early on ProgramBench».
- Amazon: «On complex SOPs the baseline degrades most among capable arms (−8.2 points), while orchestration-v2 (72.9%) and CSE-high (71.1%) hold up» — [Nandi et al., §4.4 (сложные SOP)](https://arxiv.org/abs/2611.12953). Авторы: «No correlation is significant (n=13 needs |ρ| > 0.56), so we frame these as workload-fit hypotheses».
- Fortuna & Bertalanič: при общей ошибке элемента (item-level) команды не помогают: «The item-level component accounts for a median 0.906 of the error variance over items» — [абстракт](https://arxiv.org/abs/2611.16315).
- Lyu et al.: «Single leads both multi-agent setups at almost every budget on NL2Repo, where the agent has only a written specification» — [§3](https://arxiv.org/abs/2611.33893).
- Lyu et al., Finding 1: «on randomly drawn tasks, subagents add a small gain in final score at several times the cost of a single agent, and at equal cost a single agent matches or beats them» — [§3](https://arxiv.org/abs/2611.33893).

### Inferences
- Общий признак выигрыша: задача с распределённой информацией или с эталоном для проверки, чтобы отбирать лучший из нескольких результатов. Два из трёх указанных случаев — это та же идея, что «проверка по внешнему сигналу».
- Общий признак проигрыша: общий контекст, последовательные зависимости, и одиночный агент, который умеет сам себя проверить (см. Q4).

### Gaps
- PACE, Табл. B.9 разбивает контрасты по домену и по «verification affordance» (358 контрастов категорий A и 474 категорий B/C). Числа по этой разбивке в записку не выписаны: не сверены полностью.

---

## Q3. Какие разборы отказов приведены?

### Takeaway
Главные механизмы, описанные в окне: единогласная ошибка (дебаты делают её уверенной), ошибка одного элемента, общая для всех агентов (Fortuna & Bertalanič), раннее прекращение работы одного агента (Lyu et al.), плохая реализация (Amazon v1), и координационная задержка (Lyu et al.: главный агент пишет файл связи позже).

### Cited Findings
- PACE, MMLU-Pro: «debate ends unanimous and wrong on 16.4% of items against 2.4% for five independent draws (ECE 0.271 vs. 0.079, Figure 3c)» — [PACE, §5.2](https://arxiv.org/abs/2611.17610).
- Fortuna & Bertalanič: «The protocols differ most in their effect on disagreement: with peers D falls from 0.221 to 0.048 OOM, whereas under self-revision it rises to 0.427» — [раздел «Revision without peers»](https://arxiv.org/abs/2611.16315). Это вариант конформизма: сходство растёт, точность нет.
- Fortuna & Bertalanič: «Mixing five models of similar accuracy reduces error by 6.6% relative to their own homogeneous teams, but no mixture improves on the most accurate model» — [абстракт](https://arxiv.org/abs/2611.16315).
- Lyu et al.: одиночный агент «stops at 47% of the hidden tests, whereas with subagents it reaches 77%» (atlas, GPT-5.6 Sol) — [§3 RQ1](https://arxiv.org/abs/2611.33893). Самопроверка: «telling a single agent in one sentence to probe the reference program first» — там же, аннотация.
- Lyu et al.: «the tests run the whole program end to end … Multi's main agent writes this file later than Single does (median 11.6 against 9.0 minutes)» — [§3](https://arxiv.org/abs/2611.33893).
- Amazon: «a poorly built multi-agent system can underperform a good single agent» — [Выводы](https://arxiv.org/abs/2611.12953); orchestration-v1 (58.2) ниже FC (67.4) — Табл. 2.
- Amazon, деградация: «where skills are poor, the added selection-and-execution machinery hurts more than it helps, sometimes silently (on referral_v2 the degraded skill drops the …)» — [§4.2](https://arxiv.org/abs/2611.12953).
- AIEMH (аннотация): «forces high rates of systemic failure in which all models err on nearly the same queries» — [2612.11677](https://arxiv.org/abs/2612.11677).
- 2612.05071 (аннотация): «multi-agent systems are substantially more likely to execute model-generated code, often without isolation» — [аннотация](https://arxiv.org/abs/2612.05071).

### Inferences
- Дебаты при единогласии не исправляют ошибку и повышают уверенность: PACE, 16.4% против 2.4%. Это объясняет, почему дебаты не обгоняют self-consistency при тех же токенах.
- Ошибки элемента общие для моделей и агентов, поэтому число агентов не помогает (Fortuna & Bertalanič; AIEMH).

### Gaps
- Не найдено в окне работы, которая измеряет сбой распространения ошибки (error cascade) в контролируемом бюджете. 2606.07937 (Hallucination Cascade) — вне окна, не читал.

---

## Q4. Приписывают ли авторы выигрыш МАС дополнительным токенам или выборкам?

### Takeaway
Да, три работы в окне приписывают выигрыш выборкам, пересмотру или самопроверке, а не взаимодействию агентов. Для двух из них это подтверждено контрольным плечом. Одна работа (PACE, H2) находит эффект взаимодействия при распределённой информации.

### Cited Findings
- PACE: «Multi-agent language model evaluations often compare a communicating system with a single greedy pass, which confounds coordination with extra samples and test-time compute» — [абстракт](https://arxiv.org/abs/2611.17610). Выборки снижают разницу: «the sampling gap, by which the sampled baseline lowers the multi-agent difference, averages −0.036 … and 53 of the 123 paired contrasts that beat a greedy pass become nonpositive against the sampled baseline» — там же.
- Fortuna & Bertalanič: контрольный «пересмотр без соседей» — «revision without peers attains the same small gain» — [абстракт](https://arxiv.org/abs/2611.16315); в разделе: «at round 3 the difference, +0.008 [−0.002, +0.017], favours self-revision without excluding zero».
- Lyu et al.: «Self-checking … telling a single agent in one sentence … recovers most of this gain at a fraction of the cost» — [аннотация](https://arxiv.org/abs/2611.33893). Табл. 5: Single-Probe +6.7 пункта, Multi +8.8 (GPT-5.6 Sol); для GPT-6 Sol число проб почти не меняется, для GPT-6.1 Sol — меньше. Вывод авторов: «the gain … is associated with … a single agent stops checking too early» (аннотация, с осторожной формулировкой).
- Lyu et al., RQ3: «The fresh sessions make faster early progress in every comparison» — [аннотация](https://arxiv.org/abs/2611.33893). Выигрыш даёт сброс контекста, а не разделение ролей.
- 2612.09314: «a lone agent that the developer asks again resolves more tasks at the estimated cost of one delegated attempt» — [аннотация](https://arxiv.org/abs/2612.09314). Это повтор одного агента при той же цене.
- PACE, H2: при разделённых данных взаимодействие даёт эффект, который не объясняется выборками: «split-view debate exceeds split-view voting by +0.073 (pHolm = 0.007)» — [§6](https://arxiv.org/abs/2611.17610). Оговорка: сравнение с пулом меньшего бюджета.

### Inferences
- Вывод «выигрыш МАС в основном от выборок и самопроверки» поддержан тремя работами, но у каждой своя постановка. Общим остаётся то, что контрольное плечо с одним агентом и пересмотром закрывает большую часть разницы.
- Единственный случай, где взаимодействие меряется отдельно от выборок, — PACE H2 с распределёнными данными. Один набор данных, одна модель.

### Gaps
- Механизм в Lyu et al. (самопроверка) подтверждён только для GPT-5.6 Sol и одной подсказки. Для остальных моделей эффект иной.
- Авторы PACE называют свой вывод «not effects established by this corpus» для положительных кандидатов.

---

## Гипотеза Антропика: «один агент справляется так же хорошо»

**Статус гипотезы:** не подтверждена. Ниже — доказательства за и против, с разными статусами.

### За (вторичные источники; первичного текста не найдено)
- Пост Ofir Press (X): «Anthropic has shown in a few of their recent system cards that multi-agent swarms don't surpass single-agent systems on ProgramBench, they just get the same accuracy but do it faster» — статус: **сниппет** (социальная сеть, ссылка из выдачи: https://x.com/OfirPress/status/2128595934590435602).
- Пост AGTP (X): «Anthropic just told companies to use fewer subagents in their AI systems today» — статус: **сниппет** (https://x.com/AGTPinsights/status/2114075677825863827). Дата и текст первичного документа не проверены.
- The Decoder: «Anthropic says one AI agent beats many subagents now that models can handle complexity alone» — статус: **сниппет** (только заголовок из выдачи; страница не открылась, домен закрыт в сети сессии).
- DEV Community: описан «October 2026 Anthropic piece» о сворачивании субагентов в один цикл — статус: **сниппет**, помечено в выдаче как непроверенное.
- Ранее: «Building Effective Agents» (рекомендация простейшего решения; вторичное описание в выдаче) — статус: **сниппет**.

### Против или осложняет (в том числе первичное и полный текст)
- Anthropic research system (июнь 2025, по выдаче): Opus 4 lead и Sonnet 4 субагенты дали «90.2 percent» над одиночным Opus 4; «multi-agent systems use about 15x more tokens than chat interactions» — статус: **сниппет** (вторичное описание; первичный текст не читал).
- Lyu et al. (полный текст, §1): «Anthropic reports that token usage alone explains 80% of the performance variance of its multi-agent research system, and that most coding tasks contain fewer truly parallelizable parts than research» — статус цитаты: **сниппет** (Anthropic не читан; факт описан в полном тексте 2611.33893).
- Lyu et al., реплика на Claude Code с Opus 5.5: «We also observe similar patterns in a smaller replication with Opus 5.5 on Claude Code» — [аннотация](https://arxiv.org/abs/2611.33893). Это Claude-специфичный результат, но маленький: «similar patterns» означает малый выигрыш при большей стоимости.
- Lyu et al., Finding 1: при равной стоимости одиночный агент не хуже — то же для кодирования с GPT-моделями (не Claude) — [§3](https://arxiv.org/abs/2611.33893).

### Вывод по гипотезе
- Для кодирования в окне есть сильное указание: команда субагентов при равной стоимости не лучше одного агента (Lyu et al.). Для исследовательских задач (research system) вывод не проверен в окне.
- Что Anthropic говорит в 2026 году, не установлено: первичные документы не найдены. Если пользователь ссылается на конкретный текст, его надо открыть на anthropic.com и сверить.

---

## Что говорят вне окна (контекст, не более 5 пунктов)

1. [Tran & Kiela, arXiv 2604.02460](https://arxiv.org/abs/2604.02460) (v1 2026-04-02). Статус: **сниппет**. Из выдачи: «a single agent consistently matches or outperforms multi-agent configurations» при «equal thinking token budgets». Прямо цитируется в PACE (введение), как «Parity in thinking tokens lets a single agent match or beat debate across nonvacuous budgets».
2. [Zhang et al., arXiv 2510.20963 «When and Why Does Multi-Agent Debate Fail»](https://arxiv.org/abs/2510.20963) (2025-10). Статус: **сниппет**. Противоположный результат: «under the same token budgets across all benchmarks, ColMAD achieves better performance than SA with test-time scaling using self-consistency» (выдача; не сверено с текстом).
3. [arXiv 2610.23246 «Think More or Read More?»](https://arxiv.org/abs/2610.23246) (ID 2610, дата API не сверена). Статус: **сниппет**. Из выдачи: «self-consistency matches or beats deployed debate at 93% of 980 matched window-and-group-size settings».
4. [arXiv 2609.04217 «At Equal Inference Cost, Multi-Agent Structure Does Not Beat a Single Frozen Agent»](https://arxiv.org/abs/2609.04217). Статус: **сниппет**. Аномалия: ID 2609, дата API 2026-06-25. Из выдачи: «the evolved team only ties the single agent, and the team's 1.8-2.5× call overhead consumes much of the budget». Дата не разрешена.
5. [arXiv 2605.00914 «The Cost of Consensus»](https://arxiv.org/abs/2605.00914) (дата по прошлой записке 2026-04-29, ID 2605 — не сверено). Статус: **сниппет**. Из выдачи: «a 2.1×–3.4× token cost multiplier over isolated self-correction».

Не вошло в лимит: 2609.35875 (Beyond Symmetric Agents, ID 2609; из выдачи: «ties or even loses to self-consistency sampling at 1.6× the wall-clock and 3.4× the token cost», сниппет); 2611.00460 (2026-10-30, по прошлой записке: голосование 88.0% против 88.3%, сниппет); 2605.09618 (2026-05-10, по прошлой записке, не перепроверено).

---

## Аномалии и проверки, которые надо сделать до ссылки

- **Lyu et al., §4.2 против Табл. 2 (Amazon).** В Табл. 2: Orchestration-v2 75.6, FC 67.4. В тексте §4.2 и Выводах: «74.4% versus 65.6%». Какая выборка в тексте — не разобрал. До ссылки сверить.
- **Amazon, множители токенов.** В Выводах: «every non-baseline arm uses 1.5–4.8× the tokens». В Табл. 2 минимум 1.4× (Orchestration-v1). Расхождение не разобрано.
- **Lyu et al., Табл. 4, «Score at $3» для Multi = 0.0.** Смысл не разобран (вероятно, нет точек до этой стоимости).
- **PACE, статус «полный текст».** Прочитаны выборочно. Утверждения про «best observed score across MAS system entries» взяты из приложения (строка «report the best observed score across MAS system entries»), и это попадает под критику PACE о смещении базы. Авторы сами пишут, что «per-entry baseline scores are not published».
- **Дата ID 2609.04217** (API 2026-06-25, ID 2609) — не сходятся. Не вошла в окно, но в прошлых записках упоминалась как сентябрьская.
- **2611.17610, скачивание.** `arxiv_text.py` вернул код 1 («папка не пуста»): текст взят из уже скачанной папки, `pdf.txt` и `html.txt` там есть. Повторного скачивания не делал.
- **Ссылка на AIEMH (2612.11677).** Текст прошлой записки (полный текст частично) в этой сессии не перепроверен.

---

## Пути к материалам

- Папка загрузок: `/tmp/claude-0/-home-user/e9007c53-a70b-570f-9ef4-2627c7c791ba/scratchpad/lit/` (PACE: `2611.17610/pdf.txt`; Lyu et al.: `2611.33893/pdf.txt`; Fortuna & Bertalanič: `2611.16315/pdf.txt`; Amazon: `2611.12953/pdf.txt`; MeterRouter: `2611.34327/pdf.txt`).
- Прошлая записка, с которой сверялось: `/home/user/Neu/research_notes/Свежие препринты Neu декабрь 2026/crowds_councils.md`.
- Смежная записка этой же папки (не читалась в этой сессии): `anthropic.md`, `industry_other_labs.md`.
