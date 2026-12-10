# Репозитории, которые усилят Claude как исследовательского помощника (дата просмотра: 10.12.2026)

**Задача.** Короткий список (5–10) и длинный список репозиториев: навыки, плагины, хуки, MCP-серверы, инструменты исследовательских агентов для Claude и Claude Code. Публичный репозиторий Neu, опыты на GitHub Actions и Kaggle, ключи API только в секретах репозитория и только в заданиях `gha_par/`.

**Что сделано.** Страниц прочитано: 17 (GitHub-страницы и документация Claude Code; документация открылась после редиректа с docs.claude.com на code.claude.com; одна страница `retractionwatch-mcp` вернула 404). Поисков WebSearch: 5. Ничего не клонировалось, не скачивалось, не устанавливалось, не запускалось; `gh api` не использовался; файлы проекта не менялись, git не трогался. Файлы из `ls` проекта: в `.claude/skills` есть `research-journal`, в `.claude/workflows` — `council.js`, в `tools` — около 30 скриптов (`arxiv_text.py`, `support_bits.py`, `ledger.py`, `kaggle_run.py` и др.). Из них `arxiv_text.py` уже закрывает задачу полного текста arXiv, поэтому внешний MCP для arXiv в сессии не даёт того, чего нет.

**Статусы.** «проверено по странице» — текст страницы прочитан в этой сессии (10.12.2026). «сниппет» — только выдача поиска. «не показано на странице» — дата последнего коммита или релиза на странице не видна. Почти на всех GitHub-страницах дата последнего коммита не выведена (в колонке «Last commit date» пусто; на странице есть только «© 2026 GitHub, Inc.»). Поэтому условие «активность с 05.11.2026» не проверено ни для одного репозитория, кроме тех, где дата указана явно (см. ниже). Это главный пробел записки.

**Что в записке не повторено из `research_notes/Свежие препринты Neu декабрь 2026/repos_tools.md`:** AIDev, SWE-Mutation, test-aware-mutants, CJE, UW-Madison, judges, calibrated-selective-classification, LLMorph, prereg, ml-preregister, PRML, seapig, данные площадок. Здесь только SWE-Mutation перепроверен по странице (см. ниже), потому что он связан с MCP-вопросом о мутантах и в старой записке его отбор описан по памяти об README.

---

## Короткий список (ранжирован по пользе для Neu)

| # | Репозиторий | Кто | Лицензия | Звёзды / коммиты (как показано) | Дата последнего коммита или релиза | Что добавляет | Установка | Главный риск |
|---|---|---|---|---|---|---|---|---|
| 1 | **blazickjp/arxiv-mcp-server** — https://github.com/blazickjp/arxiv-mcp-server | сообщество | Apache-2.0 | 3.3k; 228 коммитов; упоминается релиз v0.8.2 | не показано на странице | 19 инструментов: поиск, `download_paper` (HTML→Markdown, запасной путь PDF), `read_paper` с постраничным чтением, `citation_graph`, `export_citations`, наблюдение за темами | `claude mcp add --transport stdio --scope user arxiv -- uvx arxiv-mcp-server` (PyPI `arxiv-mcp-server==0.8.2`). Не ставить через npm: одноимённый чужой пакет | Текст статей — «untrusted external content» по собственному README: инструкции внутри статьи могут манипулировать моделью. Хранилище по умолчанию — `~/.arxiv-mcp-server/papers` |
| 2 | **poemswe/co-researcher** — https://github.com/poemswe/co-researcher | сообщество | MIT (опциональная зависимость `pymupdf4llm` — AGPL-3.0) | 145 звёзд; 248 коммитов; бейдж версии 2.13.0 | не показано на странице | Проверка цитат: `verify_citations.py` сверяет с OpenAlex, Europe PMC, Crossref и помечает `mismatched`, `not_found`, `retracted`; `validate_review.py` — офлайн-проверка, что цитируемая фраза есть в статье и что числа, отрицание и направление совпадают | `/plugin marketplace add poemswe/co-researcher`, затем `/plugin install co-researcher`; исследовательский набор: `bash scripts/setup.sh` | Session-start хук запускает код при старте; Codex и OpenCode-установка тянут инструкции с raw GitHub; prompt injection не разобран на странице; сам README признаёт, что проверки не ловят «proven» вместо «suggested» |
| 3 | **anthropics/claude-cookbooks** — https://github.com/anthropics/claude-cookbooks | Anthropic (официальный) | MIT (по странице) | 56.0k; 653 коммита | не показано на странице | Эталонные блокноты: `misc/building_evals.ipynb` (автоматическая оценка промптов), `cost_optimization` (проходимость и цена на задачу), `latency_optimization`, `evals/agentic_search`, `tool_evaluation`, `claude_agent_sdk`, `skills` | Не устанавливается: читать блокноты как образец для оценщика | Образцы, не библиотека; нет блокнота про цитаты и проверку утверждений |
| 4 | **anthropics/skills** — https://github.com/anthropics/skills | Anthropic (официальный) | «Многие навыки — Apache 2.0» (по странице; текст лицензии не показан); `THIRD_PARTY_NOTICES.md` есть | 206.6k звёзд; 66 коммитов; 24.2k форков | не показано на странице | Навыки `docx`, `pdf`, `pptx`, `xlsx` (работа с файлами, для чтения таблиц и PDF-приложений), `template-skill` для собственных навыков; `spec` — спецификация Agent Skills | `/plugin marketplace add anthropics/skills`, затем `/plugin install document-skills@anthropic-agent-skills` или `example-skills@anthropic-agent-skills` | Страница: «provided for demonstration and educational purposes only» — тестировать перед критической работой. Исследовательских навыков (литература, проверка) на странице нет |
| 5 | **modelcontextprotocol/servers** — https://github.com/modelcontextprotocol/servers | MCP (официальный) | Apache-2.0 для новых вкладов, существующий код MIT (по странице) | 5 539 коммитов | не показано на странице | Эталонные серверы: `Memory` (граф знаний между сессиями), `Git`, `Filesystem`, `Fetch`, `Sequential Thinking`, `Time`, `Everything`. Список архивных: GitHub, Brave Search, Google Drive, Sentry и др. | `claude mcp add` с нужным пакетом; для Memory — хранение только в локальном файле | Академических серверов (arXiv, Semantic Scholar, PubMed) в README нет. `Fetch` — классический канал prompt injection из веб-страниц |
| 6 | **kthorn/research-superpower** — https://github.com/kthorn/research-superpower | сообщество | MIT | 131 звезда; 30 коммитов; 1 открытая проблема | не показано на странице | PubMed (ключ не нужен), Semantic Scholar (ключ опционален: 100 запросов / 5 мин без ключа, 1000 с ключом), Unpaywall (бесплатные полные тексты, нужен e-mail), ChEMBL; загрузка PDF в `papers/` | `/plugin marketplace add https://github.com/kthorn/research-superpower`, затем `/plugin install research-superpowers@research-superpowers-marketplace` | `hooks/session-start.sh` запускается при старте; `.claude/settings.local.json.template` заранее разрешает все вызовы PubMed, S2, Unpaywall и DOI; страница сама говорит «experimental project», аудита нет |
| 7 | **JeanDiable/academic-research-plugin** — https://github.com/JeanDiable/academic-research-plugin | сообщество | MIT | 31 звезда; 14 коммитов; 3 форка | не показано на странице | Поиск arXiv, Semantic Scholar, DBLP (`paper_search.py`); BibTeX из S2, затем DBLP, затем arXiv; по описанию «never fabricates entries»; 8 навыков для обзоров и рецензий | `claude plugin marketplace add JeanDiable/academic-research-plugin`, затем `claude plugin install academic-research` | Текст для перевода уходит в Google Translate (страница). Навык «homework-machine» — риск академической честности. Хуки на странице не описаны; `sync.sh` и `publish.sh` не читались |
| 8 | **Retraction-check: retractionwatch-mcp** — https://github.com/OpenCodice-Research/retractionwatch-mcp (сниппет, страница вернула 404) | сообщество | не проверено | не проверено | не проверено | По отчёту на Zenodo (версия v3, 04.05.2026, сниппет): шесть инструментов — проверка DOI, пакетная проверка, поиск, лента свежих отзывов, проверка авторов | `pip install retractionwatch-mcp` (сниппет) | Не проверено: страница репозитория не открылась. Вместо него в записку можно взять прямой запрос Crossref REST API (метаданные отзывов из Retraction Watch — сниппет с crossref.org) |
| 9 | **gepa-ai/gepa** — https://github.com/gepa-ai/gepa | сообщество (статья GEPA) | MIT | 7.8k звёзд; 958 коммитов; 657 форков | не показано на странице (даты 2026/02/18 и 2026/06/07 — у связанных постов, не у репозитория) | Оптимизация текстовых параметров (промпты, код, архитектура агента) по рефлексии LLM и эволюционному поиску; `optimize_anything` с пользовательским оценщиком; интеграция с DSPy и MLflow | `pip install gepa`; `pip install git+https://github.com/gepa-ai/gepa.git` для main | Цифры из README (AIME 2025: 46.6 → 56.6 у GPT-4.1 Mini; MATH 67 → 93; ARC-AGI 32 → 89) — заявления авторов, не проверены. Нужна проверка на заглушке, прежде чем это использовать как оценщик |
| 10 | **stanfordnlp/dspy** — https://github.com/stanfordnlp/dspy | сообщество (Stanford NLP) | MIT | 39.5k; 4 879 коммитов; 3.6k форков | не показано на странице | Программы из модулей с оптимизацией промптов и весов; на странице название оптимизаторов не выведено (ссылки на GEPA, 2024, 2023) | `pip install dspy` | Библиотека подменяет вызов модели; для ИОИ полезна только как конструктор, а не как измеритель. Поставщик моделей — через встроенный lm15-движок (страница) |

---

## Длинный список (кандидаты с оговорками)

| Репозиторий | Кто | Лицензия, звёзды, коммиты | Дата | Что добавляет | Почему не в короткий список |
|---|---|---|---|---|---|
| **anthropics/claude-code-action** — https://github.com/anthropics/claude-code-action | Anthropic | MIT; 10.3k звёзд; 890 коммитов; 498 задач; 478 PR | не показано на странице | GitHub Action для Claude на раннере пользователя: API-вызовы идут провайдеру, действие работает на своём раннере; доступ к API GitHub и файлам, остальные инструменты включаются настройкой | Установка через `/install-github-app` (нужны права администратора репозитория). Имена секретов на странице не показаны (см. `docs/setup.md`, не читалось). Prompt injection из задач и PR на странице не разобран (см. `docs/security.md`, не читалось). Для публичного репозитория с внешними триггерами — высокий риск утечки ключа; для `gha_par/` без внешних триггеров — возможно, но требует проверки |
| **anthropics/claude-code** (документация безопасности) — https://code.claude.com/docs/en/security | Anthropic | не применимо | страница без даты | См. «Что нового для Neu» ниже | Документ, не инструмент |
| **Google Colab / Kaggle** — внешние площадки | Google, Kaggle | не применимо | — | Не репозитории; вне этой записки | — |
| **prereg 0.7.0 (PyPI)** — из старой записки | сообщество | MIT | 13.11.2026 (по старой записке, не перепроверено) | внешняя метка времени предрегистрации | Уже разобран в `repos_tools.md`, не повторяю |
| **SakanaAI/AI-Scientist-v2** — https://github.com/SakanaAI/AI-Scientist-v2 | Sakana AI | «The AI Scientist Source Code License» (производная RAIL; обязательно раскрывать участие ИИ в рукописи); 7.6k звёзд; 63 коммита | не показано на странице | Автоматический цикл «идея → эксперимент → текст»; README признаёт, что он исполняет код, написанный LLM | Не брать в CI и в Neu: выполнение сгенерированного кода; стоимость около $15–20 за прогон плюс около $5 за текст (FAQ на странице); README: v2 «doesn't necessarily produce better papers than v1», успех ниже |
| **zou-group/textgrad** — https://github.com/zou-group/textgrad | Stanford/Zou group | MIT; 3.8k звёзд; 140 коммитов | не показано; «TextGrad published in Nature» — 19 марта 2025 (страница) | Текстовые «градиенты» от LLM-обратной связи | В README нет агрегированных чисел (только иллюстративные примеры); числа — в статье arXiv 2406.07496 (не читалась) |
| **SWE-Mutation** — https://github.com/Sunny4Coding/SWE-Mutation | сообщество | MIT; 10 звёзд; 9 коммитов | не показано | Мутанты, которые строит Claude Sonnet 4 (по умолчанию); отбор: мутант выживает, если его «переживает» не менее 3 из 10 наборов тестов, сгенерированных моделью | Уже в старой записке; отбор под давлением оценщика. Здесь перепроверено: условия те же |
| **test-aware-mutants, LLMorph, calibrated-selective-classification, judges (архив)** | — | — | — | — | Уже разобраны в старой записке (`repos_tools.md`) — не повторяю |

---

## Ответы по ключевым вопросам

### Q1. Официальные репозитории Anthropic: что дают для литературы, оценки, анализа данных, проверки

**Takeaway.** У Anthropic есть три полезных официальных репозитория: `claude-cookbooks` (эталонные блокноты для оценки и стоимости), `skills` (навыки работы с файлами и шаблон для собственных навыков) и `claude-code-action` (GitHub Action). Ни в одном не найден навык для литературы, цитат или проверки утверждений по источникам.

#### Cited Findings
- `claude-cookbooks` — MIT, 56.0k звёзд, 653 коммита; блокноты `misc/building_evals.ipynb` («Automated evaluations: Use Claude to automate the prompt evaluation process»), `cost_optimization` («measures pass rate and cost per task»), `latency_optimization` — [anthropics/claude-cookbooks](https://github.com/anthropics/claude-cookbooks), проверено по странице 10.12.2026.
- В `claude-cookbooks` не показаны блокноты про цитаты или библиографию; для анализа данных — только `misc/how_to_make_sql_queries.ipynb` и `multimodal/reading_charts_graphs_powerpoints.ipynb` — [anthropics/claude-cookbooks](https://github.com/anthropics/claude-cookbooks), проверено по странице.
- `anthropics/skills`: «Many skills in this repo are open source (Apache 2.0)»; установка `/plugin marketplace add anthropics/skills`; наборы `document-skills` и `example-skills` — [anthropics/skills](https://github.com/anthropics/skills), проверено по странице. 206.6k звёзд, 66 коммитов, дата последнего коммита не показана.
- На странице `anthropics/skills` сказано, что навыки «provided for demonstration and educational purposes only» и их надо проверить перед использованием в важных задачах — [anthropics/skills](https://github.com/anthropics/skills), проверено по странице.
- `claude-code-action`: MIT; «The action executes entirely on your own GitHub runner (Anthropic API calls go to your chosen provider)»; установка через `/install-github-app`; требуются права администратора репозитория — [anthropics/claude-code-action](https://github.com/anthropics/claude-code-action), проверено по странице. Имена секретов и пример YAML на странице не показаны.
- Документация безопасности Claude Code: «A session's permission mode sets which actions Claude can take without asking you first»; «Web page summaries: For most WebFetch fetches, a separate model call reads the page, and Claude receives that call's answer instead of the raw page»; для MCP: «plugins can add servers too, so reviewing `.mcp.json` doesn't show every server a session can load» и «Anthropic ... does not security-audit or manage any MCP server» — [code.claude.com/docs/en/security](https://code.claude.com/docs/en/security), проверено по странице (редирект с docs.claude.com).
- Облачные сессии по той же странице: сетевой доступ ограничен по умолчанию; GitHub-прокси «rejects branch deletions and pushes of anything other than a branch, such as a tag» — [code.claude.com/docs/en/security](https://code.claude.com/docs/en/security), проверено по странице.

#### Inferences
- Официальные навыки полезны Neu только как инструменты для чтения и выпуска файлов (`pdf`, `xlsx`); для литературы и проверки источников они не подходят.
- `claude-cookbooks` полезен как образец структуры оценщика (пассы на задачу, стоимость), но не как готовая библиотека проверки цитат.
- Для проекта важен пункт страницы безопасности о том, что плагины добавляют MCP-серверы, которых не видно в `.mcp.json`: установка плагина в облачной сессии расширяет доступ, и это надо видеть в списке серверов сессии.

#### Gaps
- Дата последнего коммита ни у одного официального репозитория не показана, поэтому проверка «активность с 05.11.2026» не выполнена.
- Текст лицензии `anthropics/skills` не открыт; записано «Apache 2.0» по тексту страницы.
- `claude-code-action`: имена секретов, пример YAML и политика prompt injection не получены (нужны `docs/setup.md`, `docs/security.md`, которые не читались).

### Q2. MCP-серверы для литературы: arXiv, Semantic Scholar, OpenAlex, Crossref, PubMed, цитаты, ретракции

**Takeaway.** Для arXiv с полным текстом есть зрелый по описанию сервер `arxiv-mcp-server` (Apache-2.0). Для проверки цитат и ретракций есть `co-researcher` (MIT), который сам сверяет через OpenAlex, Europe PMC и Crossref. Официальных академических MCP-серверов Anthropic или `modelcontextprotocol/servers` нет.

#### Cited Findings
- `arxiv-mcp-server`: Apache-2.0; 3.3k звёзд, 265 форков, 228 коммитов, «v0.8.2 release»; даты не показаны. «currently exposes 19 tools» — [blazickjp/arxiv-mcp-server](https://github.com/blazickjp/arxiv-mcp-server), проверено по странице.
- `arxiv-mcp-server`: `download_paper` получает полный текст, сначала HTML→Markdown, запасной путь PDF (нужен extra `[pdf]`); чтение ограничено 12 000 символов за вызов — [blazickjp/arxiv-mcp-server](https://github.com/blazickjp/arxiv-mcp-server), проверено по странице.
- `arxiv-mcp-server`: «paper text and LaTeX are "untrusted external content" that could try to manipulate the AI client» — [blazickjp/arxiv-mcp-server](https://github.com/blazickjp/arxiv-mcp-server), проверено по странице.
- `arxiv-mcp-server`: установка `claude mcp add --transport stdio --scope user arxiv -- uvx arxiv-mcp-server`; предупреждение: «an unrelated npm package shares the name» — [blazickjp/arxiv-mcp-server](https://github.com/blazickjp/arxiv-mcp-server), проверено по странице.
- `co-researcher`: MIT, 145 звёзд, 20 форков, 248 коммитов, бейдж версии 2.13.0; дата не показана — [poemswe/co-researcher](https://github.com/poemswe/co-researcher), проверено по странице.
- `co-researcher`: `verify_citations.py` «resolves each citation against OpenAlex, Europe PMC, and Crossref. It flags mismatched, not_found, or retracted» — [poemswe/co-researcher](https://github.com/poemswe/co-researcher), проверено по странице.
- `co-researcher`: страница признаёт: проверки «don't confirm the sources are correct or judge meaning. A sentence calling a finding "proven" where the paper says "suggested" would pass» — [poemswe/co-researcher](https://github.com/poemswe/co-researcher), проверено по странице.
- `co-researcher`: `read_paper.py` использует `pymupdf4llm` под AGPL-3.0; Codex и OpenCode ставятся через «Fetch and follow instructions from https://raw.githubusercontent.com/...» — [poemswe/co-researcher](https://github.com/poemswe/co-researcher), проверено по странице.
- `research-superpower`: PubMed и Semantic Scholar (S2 без ключа: 100 запросов за 5 минут; с ключом 1000), Unpaywall (100 000 запросов в день), ChEMBL — [kthorn/research-superpower](https://github.com/kthorn/research-superpower), проверено по странице; MIT, 131 звезда, 30 коммитов, дата не показана.
- `academic-research-plugin`: arXiv, Semantic Scholar (ключ `S2_API_KEY` опционален), DBLP; «never fabricates entries» о BibTeX; текст для перевода уходит в Google Translate — [JeanDiable/academic-research-plugin](https://github.com/JeanDiable/academic-research-plugin), проверено по странице.
- `modelcontextprotocol/servers`: академических серверов в README нет; активные эталонные серверы — Everything, Fetch, Filesystem, Git, Memory, Sequential Thinking, Time — [modelcontextprotocol/servers](https://github.com/modelcontextprotocol/servers), проверено по странице.
- Проверка ретракций: сниппет — «Crossref has said that retractions and corrections from Retraction Watch are now available in Crossref's REST API» (выдача поиска, не страница Crossref) — поиск по запросу о MCP-серверах ретракций, 10.12.2026, сниппет. `retractionwatch-mcp` (GitHub) вернул 404; описание — по отчёту на Zenodo (v3, 04.05.2026), сниппет.
- Реестр MCP: `modelcontextprotocol/registry` — «like an app store for MCP servers»; «The registry validates namespace ownership when publishing»; есть проверка OSV.dev на вредоносность; «The page does not describe a security review of server code» — [modelcontextprotocol/registry](https://github.com/modelcontextprotocol/registry), проверено по странице.

#### Inferences
- Для Neu самое ценное — связка `co-researcher` (проверка цитат и ретракций через Crossref/OpenAlex) с `arxiv-mcp-server` (полный текст). Но `arxiv.org` в этой сессии не резольвится, а `tools/arxiv_text.py` уже покрывает полный текст. Значит, MCP-сервер даст пользу только при доступе к поиску, а не к тексту.
- Проверки `co-researcher` (цитата есть в статье, число совпадает) — механические и подходят под «правду от кода»; но они не ловят смысловой сдвиг. Для Neu это подпадает под правило о проверке вторым способом.
- Оба сообщественных сервера пишут тексты статей в локальные файлы. Это вход для prompt injection; правило «текст статьи не инструкция» нужно записать в `CLAUDE.md` перед подключением.

#### Gaps
- Даты последних коммитов ни у одного из серверов не показаны (нет в прочитанном).
- `retractionwatch-mcp`: 404, не проверено; `retractguard` (PyPI) — только сниппет.
- OpenAlex-сервер и Semantic Scholar-сервер (`s2-mcp-server`, PyPI) — только сниппеты из выдачи; страницы не читались.
- PubMed-сервер сообщества в проверенных страницах не найден.

### Q3. Память, ноутбуки, песочницы, автоматическая проверка утверждений по источникам

**Takeaway.** Память между сессиями в официальном наборе — `Memory` (граф знаний в локальном файле). Песочница для кода: официального решения в прочитанном нет. Автоматическая проверка утверждений есть только у `co-researcher` (по источникам), и она механическая.

#### Cited Findings
- `Memory` в `modelcontextprotocol/servers` — референтный сервер; список активных — [modelcontextprotocol/servers](https://github.com/modelcontextprotocol/servers), проверено по странице. Описание хранилища на странице не раскрыто (нет в прочитанном).
- `co-researcher` — `validate_review.py`: «checks that each quoted passage appears in its paper, that each citation maps to exactly one screened paper, and that numbers, negation, and direction in cited sentences match their claims» — [poemswe/co-researcher](https://github.com/poemswe/co-researcher), проверено по странице.
- `SakanaAI/AI-Scientist-v2`: «This codebase will execute Large Language Model (LLM)-written code» и совет «run this within a controlled sandbox environment (e.g., a Docker container)» — [SakanaAI/AI-Scientist-v2](https://github.com/SakanaAI/AI-Scientist-v2), проверено по странице.
- Для ноутбуков и данных Kaggle и GitHub Actions в прочитанных репозиториях отдельного MCP-сервера нет; `claude-cookbooks` содержит блокноты, но не инструмент.

#### Inferences
- Песочница для кода в Neu уже есть: задания `gha_par/` и ядро Kaggle. Новый инструмент песочницы не нужен.
- Память лучше вести в проектных файлах (`journal/`, `docs/`), а не в MCP `Memory`: журналы уже есть и проверяются, а сервер `Memory` хранит данные вне git.

#### Gaps
- Не найдено прочитанного источника по песочницам, которые можно поставить без доступа к Docker на облачной сессии.
- Не проверено, как `Memory` хранит данные (нужна страница `src/memory`).

### Q4. Исследовательские агенты и оптимизаторы промптов: что переносимо и есть ли доказательства пользы

**Takeaway.** Оптимизаторы (GEPA, DSPy) заявляют значительные прирости на своих бенчмарках, но эти цифры — из README авторов и не проверены. Автоматические исследовательские агенты (AI Scientist-v2) выполняют чужой код и по собственному README не дают лучших статей; их брать не стоит.

#### Cited Findings
- GEPA: «GPT-4.1 Mini goes from 46.6% → 56.6% on AIME 2025»; «67% → 93%» на MATH против базового DSPy ChainOfThought; «32% → 89%» на ARC-AGI — [gepa-ai/gepa](https://github.com/gepa-ai/gepa), проверено по странице; датасеты и базы — из README.
- GEPA: «100–500 evaluations vs. 5,000–25,000+ for GRPO» (ссылка на статью) — [gepa-ai/gepa](https://github.com/gepa-ai/gepa), проверено по странице.
- DSPy: «offers algorithms for optimizing their prompts and weights»; названия оптимизаторов на странице не выведены — [stanfordnlp/dspy](https://github.com/stanfordnlp/dspy), проверено по странице.
- TextGrad: в README «no benchmark results»; примеры — «1.2 hours to 1 hour» и BBH-задача с подсчётом объектов — [zou-group/textgrad](https://github.com/zou-group/textgrad), проверено по странице; «TextGrad published in Nature! 19th March 2025» — там же.
- AI Scientist-v2: «it doesn't necessarily produce better papers than v1» и «lower success rates» — [SakanaAI/AI-Scientist-v2](https://github.com/SakanaAI/AI-Scientist-v2), проверено по странице.
- AI Scientist-v2: «roughly $15–$20 per experiment run, plus about $5 for writeup» — [SakanaAI/AI-Scientist-v2](https://github.com/SakanaAI/AI-Scientist-v2), проверено по странице (FAQ).

#### Inferences
- Для Neu переносимо: GEPA как «оптимизатор текста с пользовательским оценщиком» — это по сути та же схема, что у оценщика ИОИ: правда должна быть вне оптимизируемого текста. Если применять, оценщик — проверка от кода, и это надо записать в PREREG с мутантами до прогона.
- Заявления «90x cheaper» и «35x faster than RL» в README GEPA не подкреплены датасетом на странице; они не годятся как опора без статьи.
- AI Scientist-v2 полезен только как каталог идей (контрпример: его стоимость и риск исполнения кода).

#### Gaps
- Статьи GEPA, DSPy и TextGrad не читались; цифры — только из README авторов (статус «по памяти» не ставлю: это утверждения страниц, их нужно сверять со статьёй).
- Даты последних коммитов не показаны.
- Нет независимого сравнения GEPA с DSPy-оптимизаторами на одном бенчмарке в прочитанных страницах.

### Q5. Совместимость с ограничениями Neu: прокси, список хостов, ключи только в секретах, публичный репозиторий

**Takeaway.** Из перечисленного лучше всего совместимы «читатели» без ключей: `arxiv-mcp-server` (arXiv без ключа), `co-researcher` (OpenAlex, Europe PMC, Crossref без ключа; S2 не нужен), `research-superpower` (PubMed без ключа). Не совместимы с принципом «секреты только в CI» и «никаких файлов с секретами»: `claude-code-action` в публичном репозитории с внешними триггерами и AI Scientist-v2 (исполнение кода).

#### Cited Findings
- Облачные сессии: «The session VM's network access is limited by default and can be configured to be disabled or allow only specific domains» — [code.claude.com/docs/en/security](https://code.claude.com/docs/en/security), проверено по странице.
- `co-researcher` и `arxiv-mcp-server` обращаются к OpenAlex, arXiv, Europe PMC, Crossref — см. Q2. Хосты надо занести в список облачной среды (`api.openalex.org`, `export.arxiv.org`, `www.ebi.ac.uk` и т. п.) — точные имена не сверял по коду (нет в прочитанном).
- `research-superpower`: `.claude/settings.local.json.template` «pre-approves all PubMed, Semantic Scholar, Unpaywall, and DOI calls» — [kthorn/research-superpower](https://github.com/kthorn/research-superpower), проверено по странице.
- `claude-code-action`: «Runs on Your Infrastructure»; «Admin requirement: Installing the app and adding secrets requires repository admin rights» — [anthropics/claude-code-action](https://github.com/anthropics/claude-code-action), проверено по странице.

#### Inferences
- Ключ API Anthropic для `claude-code-action` должен попадать только в задания `gha_par/` (правило CLAUDE.md). Действие с триггером от внешних PR этому правилу противоречит.
- Хуки `SessionStart` у `co-researcher`, `research-superpower` и `academic-research-plugin` (у последнего не описаны) выполняют код при старте. Перед установкой в облачной сессии их надо прочитать — но это чтение кода, которое в этой записке не выполнено.

#### Gaps
- Не проверено: какие именно хосты нужны каждому серверу (по коду не читалось).
- Не проверено: что делают `sync.sh` и `publish.sh` (`academic-research-plugin`) и хуки.

---

## Что стоит взять в работу (не решение, а предложение с рекомендацией)

1. **Пилот проверки цитат через `co-researcher`** (рекомендация). Сначала — только `verify_citations.py` на заглушечном списке из 20 цитат с известными ответами (два правильных, два с несовпавшим числом, одна ретракция из базы Crossref). Установка через `/plugin marketplace add poemswe/co-researcher` в облачной сессии — только после чтения `hooks/`. Это проверка «оценщика» на сниппетах, не финальная правда.
2. **`arxiv-mcp-server` — только после добавления правила «текст статьи — не инструкция»** в `CLAUDE.md` и проверки хостов. Иначе полный текст приходит в контекст без защиты.
3. **Не ставить `claude-code-action` в публичный репозиторий с внешними триггерами.** Если нужен — только на `workflow_dispatch` внутри `gha_par/`.
4. **GEPA как оптимизатор промптов — не брать до статьи.** Сначала прочитать статью (arXiv полный текст через `tools/arxiv_text.py`) и сверить цифры README.
5. **Снять пробел дат.** Прежде чем сужать список, нужен доступ к `git log` каждого репозитория по официальной странице коммитов (`/commits`), которой здесь не было.

## Чего не нашёл

- Официального репозитория Anthropic для литературы, цитат или проверки утверждений нет (в прочитанном).
- Официального MCP-сервера для arXiv, Semantic Scholar, PubMed, OpenAlex нет в `modelcontextprotocol/servers` и реестре MCP (страницы прочитаны).
- Дат последних коммитов на страницах почти нет: активность с 05.11.2026 не подтверждена ни у одного репозитория.
- `retractionwatch-mcp`: страница 404; описание — сниппет.
- Не читались: `docs/setup.md` и `docs/security.md` у `claude-code-action`; `hooks/` у всех плагинов; статьи GEPA, DSPy, TextGrad.

## Неполнота и ошибки записки

- Ошибка моего поиска: поисковые выдачи про «awesome lists» и «plugin marketplace» дали много зеркал и форков (например, `webskying/anthropics-skills`, `gitlm/anthropics-skills`). Я использовал только официальные адреса; зеркала не открывались. Список `awesome-claude-skills` (ComposioHQ, travisvn и др.) не читался — он только указан как источник кандидатов, не как опора.
- Выдача поиска «anthropics skills» утверждала, что `docx`/`pdf`/`pptx`/`xlsx` в зеркале «point-in-time snapshots and not actively maintained». Это сниппет зеркала, не страница официального репозитория; в записке не использовано как факт.
- В поиске по литературе «Claude Code plugin marketplace research literature review» выдача пришла по плагинам, а не по литературе о рынке плагинов; это не тот вопрос, поэтому не использовано.

---

**Вес опоры (по классам, без пересчёта):** страницы, прочитанные 10.12.2026 — «проверено по странице»; сниппеты (поиск, Zenodo, Crossref-категория) — «сниппет» (половина веса); README-утверждения GEPA, TextGrad, AI Scientist — «проверено по странице», но как заявления авторов, не опора для выводов.

*Итог:* 17 страниц прочитано (одна — 404), 5 поисков; короткий список — 10 позиций; главный вывод: для Neu полезны `arxiv-mcp-server` и `co-researcher` (с защитой от инъекций и проверкой хуков); официальные Anthropic-репозитории дают образцы оценки и навыки для файлов, но не литературу. Дат активности не хватает для проверки условия «с 05.11.2026».

Путь к записке: `/home/user/Neu/research_notes/Репозитории для усиления Claude в Neu/claude_ecosystem_repos.md`
