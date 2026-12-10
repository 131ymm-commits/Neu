# Другие лаборатории и компании: один агент против нескольких (окно 2026-11-05 — 2026-12-10)

Дата поиска: 2026-12-10. Окно включает только материалы с датой на самом источнике, которую удалось проверить. Всё, что датировано вне окна, вынесено в раздел «До окна (контекст)» (не более 5 пунктов).

Обозначения статуса чтения: «полный текст», «аннотация», «сниппет», «по памяти». Статус не повышался.

## 0. Что удалось и что не удалось открыть

- Открыто и прочитано: arXiv-страницы (аннотации) для 2512.08296, 2604.02460, 2609.04217, 2611.17610; полный текст 2611.17610 через `tools/arxiv_text.py` (PDF-текст в `/tmp/claude-0/-home-user/e9007c53-a70b-570f-9ef4-2627c7c791ba/scratchpad/lit/2611.17610/pdf.txt`).
- Не открылись (ошибка DNS, хост вне разрешённых доменов сессии): `openai.com`, `research.google`, `cognition.com`, `fortune.com`, `venturebeat.com`, `langchain.com`, `ashutoshai.com`, `fullstack.ch`. Всё, что с них взято, помечено как «сниппет» из результатов поиска.
- Не найдено в прочитанном: официальных постов OpenAI, Google DeepMind, Meta, xAI, LangChain, Cursor за окно про одиночного и многих агентов.
- Сервисы bigdata-com и lseg в этом поиске не нужны; их отказ на поиск не повлиял.
- Вызовов инструментов: около 27 (поиск и выборка).

## 1. Гипотеза автора (проверяемое утверждение)

Утверждение автора: «Антропик тоже отказывается от большого количества агентов, один справляется так же хорошо».

Что найдено по Anthropic:
- В окне первичного источника Anthropic не найдено. Единственный релевантный материал — пост «Building agents: When to fold subagents into your main agent loop» с датой 22 октября 2026 (автор — Diane Sarkis, Applied AI, по вторичным источникам). Дата вне окна (до 5 ноября). Оригинал не открылся, статус — «сниппет» (вторичные пересказы).
- Содержание по вторичным источникам: по умолчанию один цикл агента со скиллами и инструментами по требованию; субагенты оставлять, если оценки показывают, что они лучше свёрнутой версии, либо если им нужен отдельный контекст, параллельность или изоляция прав. Цитата из пересказа: «defaulting to one agent loop with skills and tools loaded as needed» (сниппет, не проверено).
- Против гипотезы в том же материале: субагенты не отменены; по пересказу, Anthropic по-прежнему использует мульти-агентную исследовательскую систему (сниппет, не проверено).

Вывод: гипотеза частично подтверждается вне окна (есть рекомендация «сначала один цикл», статус сниппет) и не подтверждается внутри окна (первичного материала Anthropic за окно не найдено). Гипотеза не проверена в полном объёме.

Что найдено по «один агент справляется так же»:
- В окне есть одна проверяемая работа с полным текстом, которая поддерживает эту сторону (arXiv 2611.17610, см. раздел 4). Её автор — один исследователь, не лаборатория.
- Против: в окне компании не отказывались от многоагентности, а расширяли её (Cognition Devin Bots, Mistral managed agents с субагентами, см. раздел 2).

## 2. Заявления и продуктовые изменения в окне

### 2.1 Cognition (Devin Bots), 17 ноября 2026
- Продукт: постоянные агенты-менеджеры с памятью, которые ведут команды агентов Devin; «Devin Bots» — «persistent, goal-owning manager agents that coordinate multiple Devin coding instances in parallel» (сниппет, по агрегации нескольких изданий, включая Fortune и Dataconomy; первичный пост Cognition не открыт).
- Дата: «Cognition launched Devin Bots on November 17, 2026» — сниппет (поиск `Cognition Devin Bots announcement`). Дата подтверждена пересказами нескольких изданий, но не страницей Cognition.
- Числа, которые приводятся: «4.5x more PRs per message» (бета-тестеры, по Cognition через вторичный источник), «usage grow tenfold in two weeks» (Fortune, через сниппет). Статус — сниппет, не проверено на первичном источнике. Цены в материалах не указаны («Bots-specific pricing was not stated in the material»).
- Тип изменения: добавлен мульти-агентный режим (менеджер — исполнители). Бенчмарков нет.

### 2.2 Cognition (Devin Fusion), июнь 2026 — вне окна
См. раздел «До окна (контекст)», п. 4.

### 2.3 Mistral (Studio, managed agents), 5 ноября 2026 (по сниппету)
- Заявлено: «Managed Agents can use skills that encode a team's procedures, isolated sandboxes for running code, and subagents that handle parts of a larger task» — сниппет (aiweekly / pasqualepillitteri / hermes-ai; дата по сниппету «Studio update on November 5, 2026»).
- Статус: публичный превью в Mistral Cloud; on-premises «expected at the end of November» — сниппет; один источник называет дату 30 ноября. Конфликт, не разрешён.
- Другое: Agents SDK по умолчанию работает с permissions «auto» — «runs tool calls without approval unless a developer sets an explicit policy» (сниппет, DEV Community). Это не про архитектуру «один/много агентов», но про ограничение вызова инструментов.
- Первичный пост Mistral не открыт. Статус всего блока — сниппет.

### 2.4 Microsoft (Agent Framework), 17 ноября 2026 (по сниппету)
- Блог Agent Framework: два пакета PyPI, 1.26.1 и 1.26.2, «uploaded to PyPI without authorization on November 17, 2026»; репозиторий снова публичен 11/30/2026 (сниппет, devblogs.microsoft.com). Отношения к мульти-агентности нет; записано для полноты.
- Magentic: статус противоречив. Пост «Microsoft Agent Framework Version 1.0» (апрель 2026, сниппет) относит Magentic-One к стабильным паттернам; один источник указывает BUILD 2026 (2 июня), другой — июль 2026; CodeMag пишет «a work in progress». Ни одна дата не в окне. Официальные release notes за ноябрь 2026 не найдены.

### 2.5 Cursor
- В окне датированного продуктового изменения не найдено. Вне окна: Cursor 2.4 Subagents (январь 2026, сниппет), Cursor 3.0 (апрель 2026), /multitask (апрель–май 2026; версия 3.2 или 3.3 — конфликт), облачные субагенты на отдельных VM (август 2026) — все сниппет.
- Один источник (Wikipedia-подобная страница, сниппет) утверждает: «SpaceX renamed the Cursor app to Grok Build on November 30, 2026». Не подтверждено ни одним другим источником; статус — сниппет, не использовать как факт.

### 2.6 Google DeepMind / Google Research, OpenAI, Meta, xAI, LangChain
- Google: блог-пост не открыт (research.google недоступен). Статья arXiv 2512.08296 — декабрь 2025, вне окна (см. раздел 5).
- OpenAI: в поиске за окно не найдено ни одного поста про multi-agent; агрегатор «OpenAI multi-agent orchestration blog December 2026» дал только старые руководства (Swarm заменён Agents SDK; «agents as tools» и «handoffs»). Датированного поста за окно нет. Нет в прочитанном.
- Meta: за окно найдено только «Meta acquisition of Moltbook» (март 2026, сниппет) — вне окна и не про архитектуру агентов.
- xAI: за окно найдены только сообщения о моделях, без агентов и субагентов. Нет в прочитанном.
- LangChain: блог недоступен; за окно ничего не найдено.

## 3. Бенчмарки в окне

Важно: ни один из найденных источников по бенчмаркам не указывает, является ли запись single-agent или multi-agent. Поэтому ответ на вопрос «top entries — single или multi» по этим данным не получен.

### 3.1 SWE-bench Pro (агрегатор, даты в окне по сниппету)
- BenchLM (сниппет): «updated December 9, 2026» — «Claude Fable 5.2 leads ... with 93%», «Claude Opus 5.5 (89.9%)», «Claude Sonnet 5.5 (81.3%)», «across 86 models». Другой агрегатор (llm-stats/llmlearner) — «64 evaluated models» и «0.930». Конфликт по числу моделей.
- SWE-bench Pro V2 (HARD): 1 декабря — «Claude Opus 5 ... 99.4%», «Gemini 4 Argon 99.2%», «Claude Fable 5.1 99.1%» (один агрегатор); 7 декабря — «Claude Opus 5 ... 98.0%», «Claude Fable 5.1 92.2%» (другой). Расхождение по Opus 5 — 99.4 против 98.0.
- Оценка статуса: все числа — сниппет агрегаторов; первичный лидерборд не открыт; названия моделей («Fable», «Argon») не подтверждены ни в одном официальном источнике из прочитанного. Использовать как неподтверждённые.
- Режим (single/multi) — нет в прочитанном.

### 3.2 Terminal-Bench 2.1 (сниппеты, даты не в окне или не указаны)
- Строка «GPT-5.6 Sol Ultra OpenAI · multi-agent 91.9» против «GPT-5.6 Sol» 88.8 — из диаграммы сторонника; на официальном tbench.ai не найдено. Дата не указана — нет в прочитанном. Статус — сниппет.
- Snorkel-таблица: «Codex CLI with GPT-6 Astra at 87.4%» (rank 1), «Claude Fable 5 under Claude Code at 83.8%» — дата не указана. Статус — сниппет.
- Harness-эффект (вторичный): «GPT-5.5 scoring 83.4% in Codex CLI but 76.4% under the Terminus 2 harness» — дата не указана. Статус — сниппет.
- Вывод: по Terminal-Bench 2.1 в окне записи с датами не найдены; мультиагентная запись одна и не верифицирована.

### 3.3 Прочие бенчмарки (BrowseComp, GAIA, HLE с инструментами, research-agent бенчмарки)
- Не искались отдельно в этом проходе. Нет в прочитанном.

## 4. Независимые работы и практики в окне

### 4.1 arXiv 2611.17610 — «PACE: More Agents, More Samples, or More Thinking?» (Mohammadabadi, один автор, Univ. Nevada, Reno)
- Дата: v1 «Fri, 13 Nov 2026 00:18:25 UTC», v2 «Sun, 22 Nov 2026 19:04:19 UTC» (страница `meta.json` / arXiv). Статус: полный текст (PDF-текст через `tools/arxiv_text.py`).
- Цитаты из аннотации (verbatim):
  - «We audit 9 published studies. Across the 72 deduplicated baseline cells that report both a greedy and a sampled baseline, the sampling gap ... averages −0.036 with studies weighted equally (negative in 64 cells), and 53 of the 123 paired contrasts that beat a greedy pass become nonpositive against the sampled baseline.»
  - «Against sampled or budget-matched baselines the mean difference is −0.042; all eight Category B/C study means are negative and the one Category D study is positive.»
  - «debate and mixture-of-agents do not clear the equal-token self-consistency frontier on MMLU-Pro (debate −0.015); on Hidden Profile, split-view debate exceeds a lower-budget pool yet trails content-mismatched placebo and four-choice chance.»
- В тексте (PDF): «516 unique multi-agent configurations ... across 9 studies»; «the multi-agent system not ahead in 74% of contrasts» (Category B/C pool, 474 contrasts, contrast mean −0.042).
- Что это не: не лабораторная работа, не новый бенчмарк. Это мета-аудит 9 чужих исследований плюс один контролируемый эксперимент с открытым весом (детали модели в прочитанном не выделены; нет в прочитанном).
- Ограничения, которые автор сам пишет: сбор «non-systematic», «five initial studies were chosen without a search protocol», 180 из 516 конфигураций из одного исследования (PDF, строка про «contributes 180 of the 516 configurations»).
- Поддерживает сторону «один агент не хуже при равном бюджете». Не решает вопрос о задачах с параллелизмом.

### 4.2 arXiv 2609.04217 — «At Equal Inference Cost, Multi-Agent Structure Does Not Beat a Single Frozen Agent» (Dylan et al., Dublin)
- Дата на странице: «25 June 2026 (v1)». Идентификатор 2609 не совпадает с датой на странице; конфликт не разрешён. В любом случае вне окна (до 5 ноября 2026) — вынесено в контекст (п. 5).
- Статус: аннотация (страница arXiv).

### 4.3 Практические материалы в окне
- Нет в прочитанном: за окно не найдено практического write-up с измеренной стоимостью и успешностью для «один агент против нескольких» с полным текстом. Вторичные пересказы («~58 percent token overhead», «~285 percent» для централизованной схемы, «15 times a single chat») — из коммерческого сниппета без даты в окне; статус — сниппет, не использовать как число без первичного источника.
- Один клиентский кейс по Anthropic (вдвое быстрее single-agent) — сниппет, вне окна.

### 4.4 Прочее найденное в окне, не открыто
- arXiv 2611.32606 «Recursive Collective Intelligence: Emergence on an Equal-Budget Ladder in Multi-Agent LLM Systems» (идентификатор 2611 — ноябрь 2026, по сниппету). Не открыт. Статус — сниппет; не использовать.

## 5. Против гипотезы и противоположные данные

- Google (arXiv 2512.08296): многоагентность сильно зависит от задачи. Аннотация (статус «аннотация»): «+80.8% relative to the single-agent baseline, on decomposable financial reasoning» и «-70.0% relative to the single-agent baseline, on sequential planning» (verbatim). Вне окна (отправлено 9 декабря 2025). В сниппете того же исследования «80.9%» и «45% saturation», «17.2x», «4.4x», «87%» — в аннотации не найдено (нет в прочитанном, сниппет-цифры не использовать).
- Практик-статья (сниппет): «the top entries ... multi-agent» не показана; вывод автора статьи, что single-agent «often beat complex systems», — мнение, не измерение.
- Cognition и Mistral в окне расширяют многоагентные функции (раздел 2) — это аргумент против «компании отказываются».
- Ограничение PACE: в аннотации не указаны модели и бюджеты для остальных 8 исследований; эффект 0.042 — среднее, не по задачам с параллелизмом.

## 6. Вывод по вопросам

1. Заявления лабораторий в окне с номерами: не найдено (OpenAI, Google, Meta, xAI, LangChain — нет в прочитанном; Cognition и Mistral — сниппеты без первичного источника).
2. Продуктовые изменения в окне: добавлены мульти-агентные режимы (Cognition Devin Bots, 17.11.2026; Mistral managed agents с субагентами, 05.11.2026 — оба сниппет). Удалений и ограничений мульти-агентности в окне не найдено.
3. Бенчмарки в окне: записи с датой в окне есть (SWE-bench Pro агрегаторы, 1 и 7 и 9 декабря), но без метки single/multi. Метку «мульти» имеет одна запись Terminal-Bench 2.1 без даты и без верификации.
4. Практики в окне с полным текстом: одна работа (arXiv 2611.17610, 13.11.2026). Она выступает за «один агент при равном бюджете», но сама не лаборатория.

## 7. До окна (контекст)

Не более 5 пунктов.

1. **arXiv 2512.08296, «Towards a Science of Scaling Agent Systems»** — отправлено 9 декабря 2025 (v3 — 8 апреля 2026). Статус: аннотация. Цитаты: «+80.8% ... decomposable financial reasoning», «-70.0% ... sequential planning», 260 конфигураций, три семейства моделей, «cross-validated R² = 0.373».
2. **arXiv 2604.02460, Tran & Kiela, «Single-Agent LLMs Outperform Multi-Agent Systems ... Under Equal Thinking Token Budgets»** — отправлено 2 апреля 2026 (v2 — 11 апреля 2026). Статус: аннотация. Утверждение: «SAS consistently match or outperform MAS on multi-hop reasoning tasks when reasoning tokens are held constant.» Модели: Qwen3, DeepSeek-R1-Distill-Llama, Gemini 2.5. Конкретных точностей на странице нет.
3. **Anthropic, «Building agents: When to fold subagents into your main agent loop»** — 22 октября 2026 по вторичным источникам. Статус: сниппет. Первичный пост не открыт.
4. **Cognition, Devin Fusion** — июнь 2026 (превью), по сниппету: «maintains frontier-level performance at 60% lower cost on FrontierCode» (Cognition, через вторичный источник). Статус: сниппет. cognition.com не открыт.
5. **arXiv 2609.04217, «At Equal Inference Cost, Multi-Agent Structure Does Not Beat a Single Frozen Agent»** — 25 июня 2026 по странице (конфликт с идентификатором 2609). Статус: аннотация. Утверждение: «Under equal inference cost, multi-agent structure adds cost without a clear benefit»; ALFWorld 0.769 (команда) против 0.754 (один агент), p = 0.80.

Не включено из-за лимита 5: arXiv 2605.01566 «Multi-Agent Reasoning Improves Compute Efficiency» (сниппет, противоположный вывод; дата на странице не открыта).

## 8. Пробелы и что проверить дальше

- Первичные страницы OpenAI, Google, Cognition, Mistral, LangChain, Cursor, Anthropic за окно — не открыты (домены вне разрешённых сессии). Нужно разрешить доступ или дать ссылки от автора.
- Официальные лидерборды SWE-bench Pro, Terminal-Bench 2.1, BrowseComp, GAIA, HLE — с метками single/multi и датами — не открыты.
- Не проверено: все числа Cognition (4.5x PR, tenfold), Mistral (даты), SWE-bench Pro V2 (99.4 против 98.0), переименование Cursor в Grok Build (30.11.2026, один источник).
- Не искалось отдельно: BrowseComp, GAIA, HLE с инструментами, research-agent бенчмарки.
- Гипотеза автора про Anthropic не подтверждена первичным источником внутри окна.
- Вопрос 2 автора («репозитории, которые усилят Claude») в эту заметку не входит и не выполнен.
