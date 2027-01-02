# Позиция и действия Anthropic: многоагентные системы против одного агента (окно 2026-11-05 — 2026-12-10)

Дата записи: 2026-12-10. Гипотеза для проверки: «Anthropic уходит от большого числа агентов; один агент справляется так же хорошо».

Честная оговорка о ходе работы: сделано больше 15 вызовов инструментов (ограничение researcher.md). Причина — несколько ссылок пришлось перепроверять, и часть страниц не открылась. Ниже перечислено, что не открылось.

## Главный вывод (Takeaway)

Первичных источников Anthropic с датой 2026-11-05 — 2026-12-10, которые прямо говорят «один агент лучше/достаточно» или «Anthropic отказывается от многих агентов», я не нашёл. Единственный найденный первичный текст с такой позицией датирован **22 октября 2026** — за две недели до окна. В окне первичные материалы Anthropic (журнал изменений Claude Code, 3–9 декабря) показывают **расширение** подагентов (фоновые подагенты, автовозобновление после перезапуска облачной сессии, «улучшенный запуск подагентов»), а не их удаление. Гипотеза «Anthropic уходит от многих агентов» опирается на материал вне окна и на вторичные пересказы; в окне она не подтверждена и местами противоречит тому, что Anthropic выпускает.

## 1. Что опубликовано в окне (2026-11-05 — 2026-12-10)

### 1.1 Журнал изменений Claude Code, записи 1–9 декабря 2026 (первичный, читался через fetch)

Источник: https://code.claude.com/docs/en/changelog (страница очень большая, 1,6 млн символов; прочитаны первые 100 000 символов — записи 2.1.334–2.1.341). Чтение: **аннотация** (ответ fetch-модели по первым 100 000 символам; полного текста не читал). Цитаты — по ответу fetch-модели, сверены с текстом только в объёме этого ответа.

Записи о подагентах, попадающие в окно:

- **2.1.335, 3 декабря 2026** — «Changed subagent progress summaries in terminal sessions on Amazon Bedrock (Mantle) and Claude Platform on AWS to use far fewer tokens by writing them from short notes». Это **снижение** токенов расходов подагентов (не удаление).
- **2.1.336, 3 декабря 2026** — «Added answering an in-process agent teammate's permission prompt from Remote Control»; «Added `CLAUDE_CODE_RETRY_WATCHDOG_MAX_SUBAGENT_MODEL_LIMIT_WAIT_MS` so unattended retry mode can end a subagent's wait at some usage limits instead of sleeping until they reset».
- **2.1.337, 4 декабря 2026** — «Fixed worktree sessions and subagents refusing commands…»; «Fixed cloud and self-hosted sessions telling Claude a workflow was lost after a restart, when it could be resumed without rerunning its finished agents».
- **2.1.339, 7 декабря 2026** — «Improved subagent launches: Claude is now less likely to pick a costlier model than your session's without being asked».
- **2.1.340, 8 декабря 2026** — «Changed Esc to also cancel a workflow that you asked to resume while Claude was working»; «Fixed workflows sometimes stopping with a "bad file descriptor" error».
- **2.1.341, 9 декабря 2026** — «[Claude Code on the web] Added automatic resuming of subagents after a cloud session restarts; you can still answer their permission prompts».

Вывод по этим записям: продукт в окне **добавляет и улучшает** подагентов и workflows (возобновление, фоновый режим, меньшая стоимость сводок, выбор модели). Ограничений или удалений в прочитанном нет. Нет в прочитанном: записи 2026-11-05 — 2026-12-01 (страница не прочитана дальше первых 100 000 символов; ответ fetch-модели сам указал, что ноябрьских записей в видимом куске нет).

### 1.2 Журнал изменений Claude Code, версия 2.1.330 (20 ноября 2026) — только вторичные источники

- Дата: «Claude Code 2.1.330 shipped on November 20, 2026, with about 140 changes» — claudekit.io (https://claudekit.io/en/updates/claude-code-2-1-330/); в японском обзоре — 21 ноября по времени публикации npm (https://labmemo.com/?p=63751). Чтение: **сниппет** (поиск), не открывал.
- Подагенты: «Fixed an MCP server that subagents declare being shut down when one of them finished» (havoptic.com, https://www.havoptic.com/r/claude-code-2.1.330). Чтение: **сниппет**.
- Статус: вторичный источник; официальную запись не открыл (код.claude.com/changelog в поиске не дал её текста).

### 1.3 Официальная страница «What's new» (недельный дайджест) — индекс в кэше не покрывает окно

Источник: https://code.claude.com/docs/en/whats-new. Чтение: **аннотация** (ответ fetch-модели). Самая поздняя неделя в индексе — **Week 37, 7–11 сентября 2026**. Страницы недель 45 и 46 (`/2026-w45`, `/2026-w46`) вернули HTTP 404. Записей окна дайджеста нет в прочитанном.

Прочитанные недели, относящиеся к подагентам, — **до окна** (см. раздел «До окна (контекст)»).

### 1.4 Вторичные материалы окна (только для поиска; первичных подтверждений нет)

- 3 декабря 2026 — «Don't Build Agents, Build Skills Instead», доклад Barry Zhang и Mahesh Murag (Anthropic), по словам фактчека (https://www.kunalganglani.com/blog/anthropic-moving-away-ai-agents). Дата доклада — по вторичному источнику; сам доклад не открыл. Чтение: **сниппет**. Содержание по фактчеку: «Anthropic is still all-in on agents, it just wants them built with more structure» — это пересказ фактчека, не цитата Anthropic.
- 7 декабря 2026 — статья Abby Sticha (claude.com) о forward-deployed engineers: процесс от интейка до продакшена. Многоагентности в сниппете не видно. Чтение: **сниппет** (поиск, https://claude.com/resources/articles/how-anthropics-engineers-turn-ideas-into-ai-agents — точная ссылка по поиску; не открывал).
- 8 декабря 2026 — «Unhobbling agent harnesses» (claude-api skill: команды harness-audit и prompt-audit). Дата и содержание — по сниппету. Чтение: **сниппет**. Не проверено, что статья про подагентов.
- 3 декабря 2026 — honeytokens для агентов (containing agents). Не относится к многоагентности. Чтение: **сниппет**.

## 2. Что опубликовано до окна, но влияет на гипотезу (основной материал для «против/за»)

Главный первичный документ против гипотезы «Anthropic отказывается от многих агентов» — **не в окне**:

- **22 октября 2026 — «Building agents: When to fold subagents into your main agent loop»** (claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop). Дата: «October 22, 2026» (ответ fetch-модели по странице). Чтение: **аннотация**. Цитаты (по ответу fetch-модели):
  - «a single agent with skills frequently outperformed both the one-prompt-for-everything design and the subagent design»;
  - «subagents still have their place, including at the research frontier»; сохранять подагентов, когда одна петля показывает «measurable degradation from context bloat», когда задачи «need parallel work with fresh context», когда агент «struggles to pick tools or faces conflicting system prompt instructions»;
  - «one customer comparing a multi-agent harness with a single agent loop "saw a roughly 2x faster runtime with the latter."» (число: «roughly 2x», один клиент);
  - «reduced Claude Code's system prompt for more advanced models by over 80%»;
  - «once you exceed 30-50 tool definitions in the system prompt, tool choice tends to degrade»;
  - «Even a set of 10 golden examples is enough to start.»;
  - «keep it as a subagent only if the folded version scores worse»;
  - «The following is the single loop design we'd suggest working toward.»; «If you go the multi-agent route, start with the simplest pattern».
  - Ссылка на репозиторий: «see which may make sense to fold into the main agent loop using our migration kit» → https://github.com/anthropics/single-agent-loop-kit.
  - Оговорка: «Default recommendation» в ответе fetch-модели — это её формулировка; точные слова статьи в этих пунктах не проверены дословно. Числа — из ответа модели, сверены не с полным текстом.
- **Репозиторий anthropics/single-agent-loop-kit** (https://github.com/anthropics/single-agent-loop-kit). Чтение: **аннотация** (страница GitHub через fetch). Дата последнего коммита и релиза: **нет в прочитанном**. Лицензия Apache-2.0. Статус: «Reference implementation. Not maintained and not accepting contributions.» Цитаты: «A starter kit for moving a multi-agent system ... toward one agent loop that loads skills and tools on demand.»; «The kit does not assume a single loop always wins. It measures.»; аудит даёт вердикт по каждому подагенту: «fold, merge, call as a tool, or keep». Звёзды 638, форки 58 (на момент чтения). Числа производительности в README не приведены.

Дата появления репо — не зафиксирована; вне окна по дате статьи (22.10). Если репо создан позже 5 ноября, он попадает в окно, но это не проверено.

## 3. Документы Anthropic о многоагентности (всё вне окна — контекст)

- Jun 13, 2025 — «How we built our multi-agent research system» (anthropic.com/engineering/multi-agent-research-system). Чтение: **аннотация** (fetch-модель). Числа: «A Claude Opus 4 lead with Sonnet 4 subagents beat a single Opus 4 agent by 90.2% on an internal research eval.»; «Agents use roughly 4× the tokens of chat, and multi-agent systems roughly 15×.»; «Parallelization cut research time by up to 90% for complex queries.»; «Three factors explained 95% of performance variance on BrowseComp. Token usage alone explained 80%.» Fit: «multi-agent research systems excel especially for breadth-first queries»; «some domains that require all agents to share the same context» are «not a good fit for multi-agent systems today».
- Jan 23, 2026 — «When to use multi-agent systems (and when not to)» (claude.com/blog/building-multi-agent-systems-when-and-how-to-use-them). Чтение: **аннотация**. Цитаты: «Today, multi-agent systems are often applied in situations where a single agent would perform better.»; «Start with the simplest approach that works, and add complexity only when evidence supports it.»; «The primary benefit of parallelization is thoroughness, not speed.»; «multi-agent implementations typically use 3-10x more tokens than single-agent approaches for equivalent tasks.»
- May 6, 2026 — Claude Managed Agents: multiagent orchestration в public beta (claude.com/changelog/managed-agents-multiagent-outcomes). Чтение: **аннотация**. Цитаты: «A lead agent can now delegate to specialists, and a separate grader can hold the work to a rubric you write.»; «now in public beta, under the standard `managed-agents-2026-04-01` beta header». Лимитов и цен в записи нет.
- Документация multiagent orchestration (platform.claude.com/docs/en/managed-agents/multiagent-orchestration). Чтение: **аннотация** (только первые 2 КБ превью; страница 74,5 КБ, лимиты и рекомендации в прочитанное не попали). Дата страницы — нет в прочитанном. Из превью: «Agents can act in parallel with their own isolated context, which helps improve output quality and can also improve time to completion.»; статус beta; на Bedrock — только тип `coordinator`, тип `multiagent_20261001` там недоступен.
- Oct 9, 2026 — Managed Agents: dynamic workflows в public beta (по поиску — пост @ClaudeDevs на X, https://x.com/ClaudeDevs/status/2108591328732856655). Чтение: **сниппет**. Текст из сниппета: «Claude Managed Agents dynamic workflows are now available in public beta. It's a new type of multiagent orchestration, built for your most ambitious workloads. A lead agent writes a plan that runs across many agents in phases, combining the results at the end.» Числа (до 1000 агентов, 64 одновременно, 66 из 70 багов против 14–27 у одного агента на кодовой базе в 116 000 строк) — из **вторичных** пересказов (поиск); первичного текста с этими числами я не читал. Не использовать без проверки.
- Claude Code, подагенты фоном по умолчанию: записи 2.1.198 и «Week 27 (29 июня — 3 июля 2026): subagents run in the background by default» — до окна (см. раздел 5).

## 4. Проверка гипотезы по трём частям

### 4.1 Подтверждено первичными источниками с датой в окне

- **Ничего прямого.** Ни одного первичного текста Anthropic, датированного 2026-11-05 — 2026-12-10, о том, что один агент достаточен или что многоагентность сокращается, я не нашёл.

### 4.2 Противоречит первичным источникам в окне (косвенно)

- Журнал Claude Code, 3–9 декабря 2026: добавлено возобновление подагентов после перезапуска облачной сессии (2.1.341), улучшен запуск подагентов (2.1.339), учтён выбор модели подагентов (2.1.339), сокращены токены сводок подагентов (2.1.335). Это расширение и доводка подагентов, а не уход от них.
- Managed Agents: dynamic workflows (Oct 9, вне окна) и multiagent (May 6) продолжаются; записи Claude Code от ноября–декабря не содержат снятия функций (прочитанная часть).
- Фактчек от 3 декабря (вторичный, сниппет): «Anthropic is still all-in on agents, it just wants them built with more structure».

### 4.3 Поддержано первичными источниками вне окна (не в окне!)

- 22 октября 2026 (аннотация): «a single agent with skills frequently outperformed both the one-prompt-for-everything design and the subagent design»; предложен «single loop design» как цель; подагенты сохранять только если сворачивание «scores worse».
- 23 января 2026: «Today, multi-agent systems are often applied in situations where a single agent would perform better.»
- Репозиторий single-agent-loop-kit (дата не установлена): «The kit does not assume a single loop always wins. It measures.»

### 4.4 Нет источника

- «Anthropic отказывается от многих агентов» как направление в окне — нет первичного источника.
- «Один агент справляется так же хорошо» — Anthropic в 22.10 пишет «frequently outperformed» и «better quality at lower cost and latency per task» (аннотация), то есть сильнее «так же хорошо». В январе — «often ... better», не «так же». Нейтральный тест «так же» в первичных текстах не найден.
- Численного сравнения «один агент = многоагентный» по качеству Anthropic в окне не публиковал (в прочитанном). Числа 90,2% (2025) и «roughly 2x» (один клиент, 2026-10) — не тот же эксперимент.

### 4.5 Итоговая оценка гипотезы

Гипотеза — **не подтверждена в окне; частично поддержана материалом до окна; косвенно противоречит тому, что Anthropic выпускает в окне**. Формулировку «Anthropic отказывается от многих агентов» стоит заменить на более узкую, проверяемую: «Anthropic в октябре 2026 рекомендовал сворачивать подагентов в одну петлю, если это не ухудшает оценку» — и проверять её отдельно.

## 5. До окна (контекст)

Не больше пяти пунктов, даты — из прочитанного:

1. **13 июня 2025** — «How we built our multi-agent research system» (anthropic.com/engineering/multi-agent-research-system): 90,2% против одного агента; ~15× токенов против ~4× у чата. Аннотация.
2. **23 января 2026** — «When to use multi-agent systems (and when not to)» (claude.com/blog/building-multi-agent-systems-when-and-how-to-use-them): «Start with the simplest approach that works». Аннотация.
3. **6 мая 2026** — Managed Agents: multiagent orchestration в public beta (claude.com/changelog/managed-agents-multiagent-outcomes). Аннотация.
4. **9 октября 2026** — Managed Agents: dynamic workflows в public beta (пост @ClaudeDevs на X). Сниппет; числа вторичные.
5. **22 октября 2026** — «Building agents: When to fold subagents into your main agent loop» (claude.com/resources/articles/building-agents-when-to-fold-subagents-into-your-main-agent-loop). Аннотация. Главный документ, на который опирается гипотеза.

Дополнительно вне окна (не в список пяти): Claude Code недели 22 (25–29 мая 2026, dynamic workflows «orchestrate dozens to hundreds of subagents»), неделя 24 (8–12 июня, subagents spawn subagents, цепочка до пяти уровней), неделя 27 (29 июня — 3 июля, subagents in background by default). Чтение: аннотация (страница what's new).

## 6. Пробелы (Gaps)

- Журнал Claude Code за 5 ноября — 30 ноября 2026: не прочитан (страница не открылась дальше 100 000 символов; недельные страницы 45–46 дали 404). Это главный пробел: в окне ноябрь — самая вероятная дата решения, если оно было.
- anthropic.com/engineering, anthropic.com/research, anthropic.com/news за окно: не просмотрены целиком (поиск дал только статьи claude.com/resources и сторонние). Нет в прочитанном.
- arXiv: статьи Anthropic за окно не искал (не выполнено). Нет в прочитанном.
- the-decoder.com («Anthropic says one AI agent beats many subagents...») — **не открылся**: ошибка DNS (`getaddrinfo ENOTFOUND the-decoder.com`); в сессии, вероятно, не разрешён домен. Статья датирована «about six weeks ago» по поиску — проверить нельзя. Чтобы прочитать, домен нужно разрешить в настройках сессии.
- ccleaks.com (статья «anthropic-fold-subagents-single-agent-loop-oct-2026») — тоже DNS-ошибка; из-за имени URL там октябрь 2026, но это вторичный источник.
- Официальная дата публикации репозитория single-agent-loop-kit — нет в прочитанном.
- Полный текст статьи 22.10 (claude.com) — читал через fetch-модель, не дословно.
- Лимиты multiagent orchestration (20 агентов, глубина один уровень; для dynamic workflows — 1000 и 64) — из поиска и вторичных источников; в первичной документации, которую я читал, нет в прочитанном.
- Числа из вторичных пересказов (66 из 70 багов; 14–27; 3–10×; 2×) — не сверены с первичными текстами.
- Фактчек «Anthropic moving away from AI agents» (kunalganglani.com) — вторичный, использован только как указатель на доклад 3 декабря.

## 7. Что дальше (рекомендация)

1. Дочитать журнал Claude Code постранично (offset 100000 и далее) для записей 5–30 ноября; найти все записи с subagent/workflow/teammate и сверить по версиям.
2. Открыть anthropic.com/engineering и claude.com/blog за окно, отфильтровать по «agent», «subagent», «multi-agent», «single agent».
3. Открыть claude.com/resources/articles/building-agents... полностью (через ответ модели без пересказа) и выписать дословно три условия «keep subagents».
4. Разрешить the-decoder.com в сессии, если нужна проверка «about six weeks ago».
5. Сформулировать гипотезу узко (см. 4.5) до дальнейших поисков по препринтам.
