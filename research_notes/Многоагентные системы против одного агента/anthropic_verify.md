# Проверка первичных источников Anthropic: подагенты в одном цикле и многоагентные системы (окно 2026-11-05 — 2026-12-10)

Дата записи: 2026-12-10. Исполнитель: исследователь (агент), без правки других файлов, без git.

Гипотеза автора для проверки: «Антропик тоже отказывается от большого количества агентов, один справляется так же хорошо».

## Честная оговорка о способе чтения

- Страницы claude.com и журнал изменений читались через WebFetch. Это ответ модели на заданный вопрос по странице, а не сырой текст. Цитаты в этих разделах взяты из ответа модели и **не сверены с исходным HTML побайтово**. Поэтому их статус — «аннотация», а не «полный текст». Перед публикацией цитат каждую нужно сверить с сырым текстом.
- Поиск (WebSearch) даёт только сниппеты. Их статус — «сниппет».
- Ни одна страница не прочитана как «полный текст» в смысле ограничения задания.
- Лимит инструментальных вызовов researcher.md (15) исчерпан. Поэтому часть вопросов остаётся открытой, см. раздел «Пробелы».

## Главный вывод (Takeaway)

1. **Гипотеза в окне не подтверждена.** Ни в одном прочитанном первичном источнике с датой 2026-11-05 — 2026-12-10 я не нашёл утверждения, что Anthropic уменьшает многоагентность или отказывается от неё. Прочитанные записи журнала Claude Code за 1–9 декабря 2026 показывают **расширение** подагентов: автовозобновление после перезапуска облачной сессии, фоновые агенты, повторные попытки подагентов на Vertex и Foundry.
2. **Первичные тексты, которые поддерживают направление «один агент часто лучше», существуют, но вне окна.** Это пост от 22.10.2026 (Diane Sarkis) и пост от 23.01.2026 (Cara Phillips). Оба — по формулировкам «в некоторых случаях», а не «отказ от многоагентности». Пост от 22.10 прямо говорит, что подагенты «still have their place».
3. **Сужение, а не отказ.** Формулировки Anthropic в обоих постах — «подагенты, когда...» и «один агент, когда...», без утверждения, что многоагентность вредна в целом. Гипотеза «Антропик отказывается от большого количества агентов» — это прочтение, которое требует осторожности: «fold» означает «свернуть в основной цикл в отдельных случаях».
4. **Лекция «Don't Build Agents, Build Skills Instead»** — по сниппетам, Barry Zhang и Mahesh Murag, AI Engineer Code Summit, Нью-Йорк, ноябрь 2025 (год — по сниппетам, на источнике не проверено). Это вне окна.

## 1. Пост «Building agents: When to fold subagents into your main agent loop»

### Идентификация и статус

- URL: https://claude.com/blog/building-agents-when-to-fold-subagents-into-your-main-agent-loop — **загружен, ошибок нет** (WebFetch).
- Заголовок на странице: «Building agents: When to fold subagents into your main agent loop».
- **Дата на странице: October 22, 2026.** Автор: **Diane Sarkis**.
- Совпадение с датой из задания (22.10.2026): **да**.
- Статус чтения: **аннотация** (ответ модели по странице; сырой текст не сверен побайтово).

### (a) Один агент со скиллами против подагентов — цитаты (по ответу WebFetch)

- «using fewer subagents in favor of progressively disclosed context and tools can improve quality»
- «a single agent with skills frequently outperformed both the one-prompt-for-everything design and the subagent design»
- «and often at a lower cost and latency per task»
- «most of this structure was doing work the model no longer needed done for it»
- «one clear system prompt, 4-5 thin data tools, and firm output guardrails would cover most of the use case»
- «made a consistent on-brand experience difficult to maintain» (о команде из «a dozen specialist subagents»)
- «saw a roughly 2x faster runtime with the latter» (один клиент сравнивал многоагентный харнесс с одним циклом агента)
- «starting with Opus 4.5, models became capable of managing far more in a single loop than most teams expected.»
- «rigid multi-agent structures were often what stopped the new model from doing more of the work»
- «more of your subagents can be skills and tools»

### (b) Когда оставлять подагентов — цитаты

- «subagents still have their place, including at the research frontier. Use them when:»
- «A single agent loop hits measurable performance degradation from context bloat, or»
- «Multiple tasks need to be tackled in parallel with fresh context windows that can be discarded once the task is done, or»
- «A single agent struggles to select appropriate tools or there are conflicting instructions in the system prompt.»
- «They are effective at verification, parallel work, and modular permissioning.»
- «We'd only recommend a full handoff» — «when it needs to talk to the user directly»
- «Everything else can be a skill plus tools in the main loop.»

### (c) Все числа на странице (как вернул ответ WebFetch)

| Число | Контекст |
|---|---|
| «roughly 2x faster runtime» | один клиент: многоагентный харнесс против одного цикла агента; единичный пример, не бенчмарк |
| «a dozen specialist subagents» | одна компания; мешало держать фирменный стиль |
| «4-5 thin data tools» | рекомендация вместе с одним системным промптом и строгими ограничениями на выход |
| «over 80%» | Anthropic сократила системный промпт Claude Code на эту долю для более продвинутых моделей (с вынесением скиллов и инструментов) |
| «Opus 4.5» | названа отправной точкой |
| «Opus 5.5», «Fable 5.1» | названы как модели, где нельзя отключить thinking |
| «30-50 tool definitions» | выбор инструмента «tends to degrade» сверх этого числа в системном промпте |
| «10 golden examples» | достаточно, чтобы начать набор оценок |
| «one run out of two» | регрессия была только в одном из двух прогонов; поэтому прогонять задачи несколько раз |
| «Reading time 18 min» | метаданные страницы |

- Скоростей и стоимостей в долях, баллов бенчмарков на странице **нет**, кроме «roughly 2x» одного клиента. Это записано в прочитанном ответе; сырой текст не проверен, поэтому «нет в прочитанном» — оговорка.

## 2. Пост «When to use multi-agent systems» (23.01.2026)

### Идентификация и статус

- Адрес, который я пробовал первым: https://claude.com/blog/when-to-use-multi-agent-systems — **HTTP 404 Not Found**. Это не означает, что статьи нет; адрес угадан, не найден на ленте.
- Адрес, найденный поиском: https://claude.com/resources/articles/building-multi-agent-systems-when-and-how-to-use-them — **загружен**.
- Заголовок в браузере: «When to use multi-agent systems (and when not to) | Claude by Anthropic». Заголовок на странице: «Building multi-agent systems: When and how to use them».
- **Дата на странице: January 23, 2026.** Автор: **Cara Phillips**, с участием Paul Chen, Andy Schumeister, Brad Abrams и Theo Chu (раздел Acknowledgements).
- Совпадение с датой из задания (23.01.2026): **да**.
- Статус чтения: **аннотация**.

### Что сказано (цитаты по ответу WebFetch)

- Подзаголовок: «While single-agent systems handle most enterprise workflows effectively,»
- «Today, multi-agent systems are often applied in situations where a single agent would perform better.»
- «Outside these situations, the coordination costs typically exceed the benefits.»
- «Our advice? Start with the simplest approach that works, and add complexity only when evidence supports it.»
- «multi-agent implementations typically use 3-10x more tokens than single-agent approaches»
- «The primary benefit of parallelization is thoroughness, not speed.»
- «Subagents provide isolation, with each operating in its own clean context focused on its specific task.»
- «subtasks generate high context volume (more than 1000 tokens)» — порог, с которого изоляция контекста помогает.
- «When an agent has access to too many tools, performance suffers.»
- «Multi-agent architectures should be reserved for cases where they provide clear benefits.»

Числа на странице (контекст — по ответу модели):
- «3-10x more tokens» — тестирование Anthropic на эквивалентных задачах; повторено как «3 to 10 times more tokens» в разделе о параллелизме.
- «reduce token usage by up to 85%» — приписано Tool Search Tool (поиск инструментов по требованию).
- «more than 1000 tokens» — порог объёма контекста подзадачи.
- «2000+ tokens» и «50-100 tokens» — пример службы поддержки (история заказа и сводка, которую получает главный агент).
- «often 20+» и «15-20+ tools» — пороги выбора инструмента и расхода контекста на варианты инструментов.
- «40+ tools», «10-15» endpoints, «8-10» CRM tools — пример интеграции.
- «Claude Opus 4.5» — назван оркестратором, способным оценивать работу подагентов напрямую.
- «Reading time 17 min».
- Скоростных цифр и баллов **нет**; ускорение описано качественно.

Прямое сопоставление с гипотезой: этот пост даёт **количественный довод против многоагентности по стоимости токенов** (3–10 раз), но не утверждает, что Anthropic её отказывается. Он говорит «начинать с простого».

## 3. Лекция «Don't Build Agents, Build Skills Instead»

- Источник: **сниппеты поиска**, не открыт. Страница ai.engineer недоступна: **ошибка DNS** (`getaddrinfo ENOTFOUND ai.engineer`). Сеть сессии не разрешает этот хост. Пока хост не разрешён, дату и место на источнике не проверить.
- По сниппетам (статус «сниппет»): Barry Zhang и Mahesh Murag (Anthropic); AI Engineer Code Summit, New York; **ноябрь 2025**; около 16 минут. Год взят из сниппетов; на источнике не проверен.
- Тезис по сниппетам: вместо отдельного агента на каждую область — один общий агент с переиспользуемыми пакетами скиллов. Один комментарий отмечает, что лекция не утверждает, будто агенты устарели.
- Вне окна (2025). Для вопроса о 2026-11-05 — 2026-12-10 не используется.

## 4. Журнал изменений Claude Code: записи 2026-11-05 — 2026-12-10

### Источник и статус

- Документация: https://code.claude.com/docs/en/changelog — **загружена**, страница на 1 619 935 символов. Прочитаны первые 100 000 символов (ответ WebFetch). Статус: **аннотация**.
- Даты в этом источнике **показываются** рядом с версиями (это расходится с заметкой о «версиях без даты»: `raw.githubusercontent.com/.../CHANGELOG.md` даёт заголовки без дат; см. ниже).
- CHANGELOG.md на GitHub: https://raw.githubusercontent.com/anthropics/claude-code/main/CHANGELOG.md — **загружен**; заголовки версий (например, «## 2.1.341») **без дат**. Даты по нему не определяются; даты берутся только из документации выше.
- **Окно 2026-11-05 — 2026-11-30 не прочитано.** Прочитанный фрагмент начинается с 2.1.341 (9 декабря) и доходит до 2.1.334 (1 декабря). Записи за ноябрь лежат дальше в файле (вторая и последующие порции не читались).

### Записи 1–9 декабря 2026 с подагентами, командами, workflow и фоновыми агентами

| Версия | Дата (как показано) | Строка (по ответу) | Тип |
|---|---|---|---|
| 2.1.334 | 1 December 2026 | видимых строк о подагентах нет (раздел обрезан) | — |
| 2.1.335 | 3 December 2026 | «Changed subagent progress summaries in terminal sessions on Amazon Bedrock (Mantle) and Claude Platform on AWS to use far fewer tokens by writing them from short notes» | снижает расход токенов; цены списка не меняет |
| 2.1.335 | 3 December 2026 | «Updated the `/claude-api managed-agents-onboard` Bug hunter template to run at most 20 agents at once, matching the Claude Console» | **ограничивает** параллельность шаблона |
| 2.1.335 | 3 December 2026 | «Added `/claude-api harness-audit` to find agent harness code written for older models (loop limits, sub-agents, …)» | добавляет |
| 2.1.336 | 3 December 2026 | «Added answering an in-process agent teammate's permission prompt from Remote Control» | добавляет |
| 2.1.336 | 3 December 2026 | «Added `CLAUDE_CODE_RETRY_WATCHDOG_MAX_SUBAGENT_MODEL_LIMIT_WAIT_MS` so unattended retry mode can end a subagent's wait at some usage limits instead of sleeping until they reset» | добавляет настройку |
| 2.1.337 | 4 December 2026 | «Fixed background subagents that had stopped to wait on a Monitor watch not waking…» (и другие исправления) | исправление |
| 2.1.339 | 7 December 2026 | «Improved subagent launches: Claude is now less likely to pick a costlier model than your session's without being asked» | **ограничивает** выбор дорогой модели для подагентов |
| 2.1.339 | 7 December 2026 | «Improved recovery on Vertex and Foundry when a server error cuts off a response: `claude -p` and subagents now wait between retries and retry up to the retry limit» | меняет поведение повторов |
| 2.1.340 | 8 December 2026 | «Changed Esc to also cancel a workflow that you asked to resume while Claude was working» | меняет поведение |
| 2.1.341 | 9 December 2026 | «[Claude Code on the web] Added automatic resuming of subagents after a cloud session restarts» | добавляет |
| 2.1.341 | 9 December 2026 | «Improved the agents view: while it's open, agents that have finished usually stay ready for up to 4 hours instead of one» | меняет |

- **2.1.338: дата не показана** в прочитанном фрагменте («not shown in the content»). Даты не выводились.
- В прочитанном окне **ни одной записи о сокращении или удалении многоагентных функций**. Единственные «ограничивающие» записи — лимиты параллельности (20 агентов в шаблоне) и выбор модели для подагентов (2.1.339).

## 5. Листинг anthropic.com/engineering

- https://www.anthropic.com/engineering — **загружена**. Статус листинга: **аннотация** (ответ модели по 24 видимым из 30 заявленных статей).
- Записи в окне 2026-11-05 — 2026-12-10:
  - **6 Nov 2026 — «The components of agent memory»** — о агентах (память агента). Про многоагентные системы по отрывку не сказано. Полный текст не читался.
  - 13 Nov 2026 — «Building strong safety evaluations» — отношение к агентам не определено по заголовку и листингу.
  - 25 Nov 2026 — «Migrating our Messages API to Rust» — не про агентов.
- Записи вне окна с отношением к теме: 22.10.2026 не здесь (это claude.com); 26 Nov 2025 «Effective harnesses for long-running agents», 16 Oct 2025 «Equipping agents for the real world with Agent Skills», 11 Sep 2025 «Writing effective tools for agents — with agents». Все вне окна, не читались.
- **Не проверены** листинги anthropic.com/research, anthropic.com/news и claude.com/blog (лимит инструментов). Это пробел.

## 6. Есть ли в окне первичное заявление о сокращении многоагентности

- **В прочитанном — нет.** Проверено: два поста (22.10 и 23.01, оба вне окна), журнал Claude Code за 1–9 декабря, листинг engineering. Ни в одном нет фразы «Anthropic отказывается от многоагентных систем» или «сокращает подагентов» как решения компании.
- **Не проверено:** research, news, claude.com/blog (листинги и посты за ноябрь), журнал Claude Code 5–30 ноября, посты 13 ноября и 25 ноября (только заголовки). Поэтому вывод «нет» касается только прочитанного.
- Поисковые запросы: точное название поста (найдено на claude.com/resources), «When to use multi-agent systems» claude.com (найдено на claude.com/resources), «Don't Build Agents, Build Skills Instead» (найдено сниппетами). Вторичные статьи о посте 22.10 (i10x.ai, madrobot.blog, n8nlab.io и др.) **не открывались**; их утверждения («Opus», «2x», «three cases») я не использовал как первичные.

## Вердикт по гипотезе (с учётом ограничений)

- **Не подтверждено в окне.** Первичные источники Anthropic в окне, которые я прочитал, расширяют подагентов.
- **Частично подтверждено вне окна** как направление «один агент часто достаточен»: пост 22.10.2026 (Sarkis) и пост 23.01.2026 (Phillips). Но их тон — условный («when», «in some cases»), а не отказ.
- **Прочтение «Anthropic отказывается»** — слишком сильное. Точнее: Anthropic рекомендует начинать с одного агента и добавлять подагентов по критериям (контекст, параллелизм, специализация).

## Пробелы (что не закрыто)

1. Журнал Claude Code, 5–30 ноября 2026: не прочитано (за пределами первых 100 000 символов).
2. Листинги anthropic.com/research, anthropic.com/news и claude.com/blog за окно: не открыты.
3. Посты 13 ноября («Building strong safety evaluations») и 25 ноября (Rust): не открыты; отношение к агентам по заголовкам не определено.
4. Лекция: источник ai.engineer недоступен (DNS). Дата ноябрь 2025 и состав — по сниппетам.
5. Пост 22.10: цитаты — по ответу модели; сверка с сырым текстом не выполнена.
6. Адрес «claude.com/blog/when-to-use-multi-agent-systems» — 404; причина не выяснена (возможно, неверный адрес). Найденный адрес — claude.com/resources/articles/building-multi-agent-systems-when-and-how-to-use-them.
7. Версия 2.1.338 — дата не показана в прочитанном.
8. Не проверено, менялась ли документация подагентов (docs.claude.com / code.claude.com/docs/en/sub-agents) в окне.

## Сводка статусов

| Источник | Статус |
|---|---|
| claude.com/blog/building-agents-when-to-fold-subagents-into-your-main-agent-loop (22.10.2026) | аннотация |
| claude.com/resources/articles/building-multi-agent-systems-when-and-how-to-use-them (23.01.2026) | аннотация |
| claude.com/blog/when-to-use-multi-agent-systems | не открыт: 404 |
| code.claude.com/docs/en/changelog (1–9 дек 2026 прочитаны; ноябрь нет) | аннотация |
| raw CHANGELOG.md (GitHub) | аннотация; без дат в заголовках |
| anthropic.com/engineering (листинг) | аннотация |
| ai.engineer/talks/CEvIs9y1uog-agent-skills | не открыт: ошибка DNS |
| Лекция «Don't Build Agents…» | сниппет |
| Вторичные статьи (i10x.ai и др.) | не открыты; сниппет, только как указатели (вторичный источник) |
