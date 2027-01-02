# Репозитории для усиления Claude в Neu: оценщик, который не обманывается

Дата поиска: 10.12.2026. Только веб-страницы и выдача поиска; ничего не клонировалось, не устанавливалось, не запускалось; git не трогался.

**Важно о цифрах.** Звёзды, лицензии и даты ниже взяты со страниц GitHub и PyPI через WebFetch. Такие страницы передаются маленькой модели, которая пересказывает текст; поэтому звёзды и даты — «как показано в передаче», не сырой вывод. Перед опорой их сверить руками. Выдача поиска (WebSearch) — только сниппеты, статус «сниппет». Числа из статей, которые я не открыл, не переносились.

**Что уже есть в Neu (проверено по началу файлов):**
- `tools/ledger.py`: `audit` — находит в тексте числа, которых нет в файлах данных; `check` — ловит нарушения протокола; `verify-plans` — порядок PLAN и результатов по git. Это покрывает часть КВ1 (сверка чисел).
- `tools/protocol_tests.py`: корпус синтетических нарушений протокола (временные git-репозитории), доля пойманных. По сути это ручные мутанты для протокола; автоматической генерации мутантов кода нет.
- `tools/test_raw_status.py` — тест белого списка полей сырого вывода (замок ERRORS № 180).
- `tools/self_calibration.py` — калибровка ожиданий Claude против исходов (балл Брайера, самообман).
- `experiments/truth.py` — ИОИ: (1 − T) + max(0, C − T), среднее по поколениям. Мера самообмана уже есть.
- `tools/numbers_check.py`, `tools/support_bits.py`, `tools/arxiv_text.py`, `tools/raw_status.py`, `tools/eval_dataset.py`, `tools/kaggle_run.py` — учёт номеров, веса опор, полный текст статей, сырой вывод, набор «ответ + правда».
- Не проверял поиском по коду Neu, есть ли уже реализация TOST, знакового теста, бутстрепа или мощности. Это слабое место: см. КВ4.

**Предыдущая записка** `/home/user/Neu/research_notes/Свежие препринты Neu декабрь 2026/repos_tools.md` (09.12.2026) уже разобрала: CJE, UW-Madison LLM-judge-reporting, judges (архив 02.04.2026), calibrated-selective-classification, LLMorph, prereg 0.7.0, SWE-Mutation, test-aware-mutants, ml-preregister template, AIDev. Здесь эти позиции не повторяются, кроме новых данных.

---

## Ключевой вопрос 1. Сверка каждого числа и утверждения отчёта с файлами данных

### Takeaway
Отдельного репозитория для этой задачи не найдено; проверка поиском не выявила кандидатов сверх того, что уже делает `tools/ledger.py audit`. Это вероятный пробел, а не вывод «такого нет в мире»: поиск по этой теме в этом сеансе не проводился отдельно.

### Cited Findings
- Выдача поиска по теме «LLM judge calibration library» дала только единичные проекты (judgecal, judgekit, judicator, calikit, Typed Evals, AWS Labs calibrated-agent-evaluation); все — сниппеты, звёзды и даты не видны — [поиск, выдача WebSearch «LLM judge calibration library github 2026»](https://awslabs.github.io/calibrated-agent-evaluation/)
- Страница `github.com/UKGovernmentBEIS/judgecal` по угаданному адресу вернула HTTP 404; judgecal известен только из выдачи PyPI — [PyPI judgecal (сниппет)](https://pypi.org/project/judgecal/)

### Inferences
- Кандидатов нет. Лучшая отправная точка — расширить `ledger.py audit` (проверка по имени файла и ключу json, а не только по наличию числа в данных), а не брать внешний инструмент.

### Gaps
- Не искал: «citation checker», «numeric claim verification», «report vs data consistency» как отдельные запросы.

---

## Ключевой вопрос 2. Калибровка оценщика и поправка на отбор (winner's curse)

### Takeaway
Зрелой библиотеки для поправки на отбор (winner's curse) на Python не нашлось. Для калибровки судьи лучший по методике ориентир — CJE (MIT, 45 звёзд); у него полезны правила выборки и аудит переноса калибровки, а не код.

### Cited Findings
- CJE (`cje-eval`): «Causal Judge Evaluation: calibrate LLM-as-judge scores against oracle labels with valid uncertainty»; MIT; 45 звёзд, 9 форков, 550 коммитов, релизов на странице нет; дата последнего коммита не показана — [GitHub cimo-labs/cje](https://github.com/cimo-labs/cje)
- Правила CJE из README: метки — случайная выборка, ручной отбор запрещён; минимум 4 размеченных промпта, практический минимум 10, рекомендовано 20 и более на политику; при переносе калибровки на вторую политику нужен отдельный «transport audit»; интервалы помечаются `[borrowed calibration]` — [GitHub cimo-labs/cje](https://github.com/cimo-labs/cje)
- Заявления CJE о покрытии (наивные 95 % интервалы покрывали эталон в 0 % случаев; интервалы CJE — около 95 %; статья arXiv 2512.11150) — это самоотчёт авторов, не проверено; статья не открыта — [GitHub cimo-labs/cje](https://github.com/cimo-labs/cje)
- Winner's curse: поиск дал R-пакеты (`WinCurse` 0.0.1, GPL-3, rdrr.io) и Python-порт методов Andrews et al. (2021) «Inference on Winners» — сниппет, репозиторий `github.com/JerryLiuMY/Winners` не открыт; статус сопровождения не проверен — [rdrr WinCurse](https://rdrr.io/github/zrmacc/WinCurse); [arXiv 2411.18569](https://arxiv.org/abs/2411.18569)
- Zoom-поправка Zrnic & Fithian (2024) — метод без найденного кода (сниппет) — [arXiv 2411.18569](https://arxiv.org/abs/2411.18569)

### Inferences
- Для Neu поправку на отбор проще и безопаснее написать самой по статье, чем тянуть пакет: правда от кода даёт точный эталон, а сама ИОИ уже меряет самообман. Внешний пакет не решает вопрос «оценщик под давлением отбора», он лишь добавляет оценку.
- Из CJE полезны не код, а три правила для PREREG: случайная выборка эталона, аудит переноса, пометка «заимствованной калибровки» в отчёте.

### Gaps
- Не открыт код Python-порта Andrews et al.; не проверено, работает ли он.
- Не найдены библиотеки для «выбор лучшего задним числом» (best-of-N selection correction) на языке Python кроме перечисленного.

---

## Ключевой вопрос 3. Мутационное тестирование оценщиков и property-based тесты

### Takeaway
Лучший кандидат для автоматической генерации мутантов кода Python — mutmut (BSD-3, 1.6k звёзд, версия 3.10.0 от 02.12.2026). Главная проблема — эквивалентные мутанты, и ни один инструмент её не снимает: это ручной шаг по правилу «мутанты до прогона». Для property-based тестов — Hypothesis (9.4k звёзд); дата и лицензия на странице не показаны.

### Cited Findings
- mutmut: «mutation testing system for Python, with a strong focus on ease of use»; BSD-3-Clause; 1.6k звёзд, 209 форков, 744 коммита; релизов на странице нет (раздел пуст) — [GitHub boxed/mutmut](https://github.com/boxed/mutmut)
- mutmut PyPI: версия 3.10.0, «Released: Dec 2, 2026», BSD-3-Clause — [PyPI mutmut](https://pypi.org/project/mutmut/)
- Ограничения mutmut по странице: mutmut 3+ не мутирует код вне функций (советует mutmut 2 для такого кода); на Windows нет fork, мутанты медленнее; фильтр типов мутаций работает только для mypy и pyrefly; тесты, которые читают `vars()`, `dir()`, `inspect.getmembers()`, видят сгенерированные имена; часть конфигураций нестабильна между минорными версиями; про эквивалентные мутанты на странице — нет в прочитанном — [GitHub boxed/mutmut](https://github.com/boxed/mutmut)
- Эквивалентные мутанты: по ESEM 2026 (Dagstuhl PDF) правило-основанные инструменты дают много эквивалентных мутантов, и mutmut назван как пример; в исследовании Major/GPT-4o: эквивалентных 2,0 % и 3,1 % — сниппет выдачи, PDF не открыт — [ESEM 2026 PDF](https://drops.dagstuhl.de/storage/00lipics/lipics-vol394-esem2026/LIPIcs.ESEM.2026.49/LIPIcs.ESEM.2026.49.pdf); [arXiv 2406.09843v5](https://arxiv.org/html/2406.09843v5)
- Meta ACH: LLM-детектор эквивалентных мутантов, точность 0,79 и полнота 0,47, после предобработки 0,95 и 0,96 — сниппет, по статье arXiv 2501.12862 — [arXiv 2501.12862](https://arxiv.org/html/2501.12862v1)
- Cosmic Ray: MIT; 670 звёзд, 1 179 коммитов; релизов на странице нет; «mutation testing tool for Python 3»; сессии сохраняют прогресс (можно остановить и продолжить); распределённый режим через Celery и RabbitMQ — [GitHub sixty-north/cosmic-ray](https://github.com/sixty-north/cosmic-ray); PyPI 8.4.6 — сниппет — [PyPI cosmic-ray](https://pypi.org/project/cosmic-ray/8.3.7)
- Hypothesis: «The property-based testing library for Python»; 9.4k звёзд, 18 194 коммита; релизов на странице нет; лицензия в тексте страницы не показана (в PyPI-выдаче старой версии 6.130.4 — MPL 2.0, сниппет, версия старая) — [GitHub HypothesisWorks/hypothesis](https://github.com/HypothesisWorks/hypothesis); [PyPI hypothesis 6.130.4 (сниппет)](https://pypi.python.org/pypi/hypothesis)
- Hypothesis при падении сокращает пример до минимального (shrinking) и работает под pytest — сниппет выдачи — [Hypothesis](https://github.com/HypothesisWorks/hypothesis)
- LLM-специфичные мутанты: LLMorpheus (JavaScript), test-aware-mutants — не для Python-кода Neu; см. предыдущую записку.

### Inferences
- Для «мутанты до прогона» нужен не новый генератор, а проверка оценщика на мутантах функции: mutmut даёт список выживших и готовый отчёт; дальше ручная проверка эквивалентности. Это прямая замена части `protocol_tests.py`, но только для кода оценщика на Python.
- Hypothesis полезен для свойств: ИОИ в [0, 2], монотонность по T, инвариант ledger (порядок PLAN раньше результатов). Сейчас это делают заранее написанные примеры.
- Cosmic Ray — второе мнение на наборе мутантов, если mutmut пропускает код вне функций (ограничение mutmut 3+).

### Gaps
- Эквивалентные мутанты: ни mutmut, ни Cosmic Ray на прочитанных страницах не описаны; статистика по ним взята из статей, не из кода инструментов.
- Не проверено, сохраняют ли mutmut и Cosmic Ray результаты для тестов на LLM-выводах (недетерминизм).
- Дата последнего коммита Hypothesis и Cosmic Ray не показана на страницах.

---

## Ключевой вопрос 4. Статистика: малые выборки, TOST, знаковый тест, мощность, бутстреп

### Takeaway
Для TOST есть готовые реализации: pingouin (`pg.tost`) и statsmodels (`ttost_ind`, `ttost_paired`). Знаковый тест, мощность и бутстреп не исследовались в этом сеансе: это прямой пробел, а не вывод.

### Cited Findings
- pingouin.tost(x, y, bound=1, paired=False, correction=False): TOST, p-значение — больший из двух односторонних; параметр `bound` задаёт область эквивалентности — [pingouin docs (сниппет)](https://pingouin-stats.org/generated/pingouin.tost.html); исходный код — [pingouin equivalence.py (сниппет)](https://pingouin-stats.org/build/html/_modules/pingouin/equivalence.html)
- statsmodels: `ttost_ind` для двух независимых выборок — [statsmodels ttost_ind (сниппет)](https://statsmodels.org/dev/generated/statsmodels.stats.weightstats.ttost_ind.html); `ttost_paired` — [statsmodels ttost_paired (сниппет)](https://www.statsmodels.org/v0.14.4/generated/statsmodels.stats.weightstats.ttost_paired.html)
- Нет в прочитанном: лицензия, звёзды, даты релизов pingouin и statsmodels (страницы GitHub не открыты в этом сеансе).

### Inferences
- Для ворот Neu («эквивалентность» в PREREG) TOST из statsmodels — самый безопасный выбор: широкое использование, ясное поведение. pingouin удобнее для таблиц.
- Пороги эквивалентности (`bound`) надо брать из PREREG до прогона, как и весь протокол; сама библиотека их не задаёт.
- Для интервалов с центром в точке оценки (правило M4, OCINT-01) ни одна из этих библиотек не делает нужного центрирования: его придётся писать самим и проверять на заглушке.

### Gaps
- Знаковый тест (sign test), точный биномиальный тест и мощность — не искались; заявлять их как «библиотечные» нельзя.
- Бутстреп для статистик с отбором — не искался.
- Не проверено, есть ли в Neu уже TOST и знаковый тест (поиск по коду не делался).

---

## Ключевой вопрос 5. LLM-харнессы (inspect_ai, lm-evaluation-harness, promptfoo) и калибровка судьи

### Takeaway
inspect_ai — лучший кандидат на харнесс: MIT, 3.5k звёзд, релиз 0.3.297 от 09.12.2026. Но его стандартные оценщики на LLM-судье надо отключить: правда в Neu — только от кода. lm-evaluation-harness и promptfoo не подходят под эту задачу.

### Cited Findings
- inspect_ai: «a framework for large language model evaluations created by the UK AI Security Institute»; MIT; 3.5k звёзд, 1.1k форков, 8 835 коммитов; README — более 200 готовых оценок; дата последнего коммита и релиза на GitHub не показана — [GitHub UKGovernmentBEIS/inspect_ai](https://github.com/UKGovernmentBEIS/inspect_ai)
- inspect_ai PyPI: последняя версия 0.3.297, «Released: Dec 9, 2026», MIT — [PyPI inspect-ai](https://pypi.org/project/inspect-ai/)
- Сниппет выдачи: в поиске встречается форк `rabeshi/inspect_ai`; официальный — UKGovernmentBEIS — [поиск «UK AISI inspect_ai github»](https://github.com/rabeshi/inspect_ai)
- lm-evaluation-harness: EleutherAI; последний релиз, упомянутый в выдаче — v0.4.7 (Zenodo) и lm-eval 0.4.12 (зеркало) — сниппеты; ориентирован на бенчмарки, без механизма правды от кода — [GitHub EleutherAI/lm-evaluation-harness (README в выдаче)](https://github.com/EleutherAI/lm-evaluation-harness)
- promptfoo: «LLM evals & red teaming», запуск локально; отдельный GitHub Action `promptfoo/promptfoo-action` — README и action в выдаче, сниппеты; стек npm/Node — [GitHub promptfoo/promptfoo (README, сниппет)](https://raw.githubusercontent.com/promptfoo/promptfoo/main/README.md)
- HELM (stanford-crfm): по README (выдача) — с 1 июня 2026 режим поддержки (maintenance mode) — сниппет; не брать — [GitHub stanford-crfm/helm](https://github.com/stanford-crfm/helm/)

### Inferences
- inspect_ai: подключается как Python-зависимость и CLI (`inspect eval`) в задание `gha_par/`; даёт журнал запусков. Что он даёт сверх текущих `run_*.py`, не проверено: нет в прочитанном, есть ли у него денежный предел на траты API (нужен для ключа с 10 € по правилам Neu) и как ведёт себя кэш. Это проверяется пробой на заглушке до выбора.
- Риск: встроенные оценщики «model_graded» — это LLM-судья, он не даёт правду от кода; в Neu их не использовать.
- Калибровка судьи для Neu — CJE и UW-Madison (предыдущая записка) как методика; код не нужен.

### Gaps
- Не открыт код inspect_ai: нет проверки, есть ли денежный предел, кэш и CI-интеграция.
- Не открыт promptfoo и lm-evaluation-harness на GitHub (только выдача поиска).
- Для Claude через API в inspect_ai не проверено, работает ли адаптер Anthropic без обхода ограничений; нет в прочитанном.

---

## Ключевой вопрос 6. Воспроизводимость, трекинг экспериментов и предрегистрация на CI

### Takeaway
В этом сеансе новых кандидатов не искал; опора — предыдущая записка (prereg 0.7.0 на PyPI, выпуск 13.11.2026, MIT, один автор). Добавлений немного.

### Cited Findings
- prereg 0.7.0 (PyPI): замораживает файл плана через sha256 и метку времени OpenTimestamps; MIT; выпуск 13.11.2026 — [PyPI prereg](https://pypi.org/project/prereg/) (проверено в предыдущей записке, не повторно)
- Из уже известного в Neu: `ledger.py verify-plans` проверяет порядок по git — близкая функция, которую prereg дополняет внешней меткой времени.

### Inferences
- Внешняя метка времени (OpenTimestamps) — полезна только если нужна проверка даты вне GitHub. По правилам Neu хеши коммитов уже доказательство; prereg — дополнение, не замена.

### Gaps
- Трекеры экспериментов (MLflow, DVC, W&B) не искались в этом сеансе; для CI-воспроизводимости Neu (GitHub Actions + файлы в `gha_out/`) они могут быть лишними.

---

## Ранжированный короткий список (по всем вопросам)

Ранг — по выигрышу для Neu против текущих инструментов и по риску. Звёзды и даты — как показано на страницах в передаче WebFetch.

| # | Репозиторий | Вопрос | Лицензия | Дата / активность | Как подключить | Что улучшит | Риски |
|---|---|---|---|---|---|---|---|
| 1 | **mutmut** (boxed/mutmut) — https://github.com/boxed/mutmut | КВ3 | BSD-3-Clause | PyPI 3.10.0, 02.12.2026 (в окне после 05.11.2026); 1.6k звёзд; релизов на GitHub не видно | Dev-зависимость и задание GHA с `mutmut run` на функциях оценщика | Автоматические мутанты кода оценщика вместо ручных операторов; список выживших | Не мутирует код вне функций (mutmut 3+); эквивалентные мутанты не снимает; Windows медленнее |
| 2 | **inspect_ai** (UKGovernmentBEIS) — https://github.com/UKGovernmentBEIS/inspect_ai | КВ5 | MIT | PyPI 0.3.297, 09.12.2026 (после 05.11.2026); 3.5k звёзд | Python-зависимость и `inspect eval` в `gha_par/`, только с кодовыми оценщиками | Журнал запусков и стандартный харнесс вместо самописных `run_*.py`, если пройдёт пробу | Большая зависимость; встроенные LLM-судьи нарушают правило «правда от кода»; денежный предел не проверен |
| 3 | **Hypothesis** (HypothesisWorks) — https://github.com/HypothesisWorks/hypothesis | КВ3 | не показана на GitHub; в старом PyPI — MPL-2.0 | дата не показана; 9.4k звёзд, 18 194 коммита | pytest-тесты свойств для ИОИ и инвариантов ledger | Ловит граничные случаи, которые примеры не покрывают | Лицензию проверить по текущей версии; дата активности не видна |
| 4 | **CJE** (cimo-labs/cje, cje-eval) — https://github.com/cimo-labs/cje | КВ2 | MIT | дата не показана; 45 звёзд, 550 коммитов | Не как зависимость: взять правила выборки и аудит переноса в PREREG | Дисциплина калибровки (случайная выборка, borrowed calibration) | Заявления о покрытии — самоотчёт, не проверено; ориентирован на LLM-судью |
| 5 | **cosmic-ray** (sixty-north) — https://github.com/sixty-north/cosmic-ray | КВ3 | MIT | дата не показана; 670 звёзд, 1 179 коммитов; PyPI 8.4.6 (сниппет) | Второе мнение на мутантах; сессии для долгих прогонов | Возобновляемые прогоны; иной набор операторов | Тяжелее mutmut; Celery/RabbitMQ — для распределённого режима не нужно |
| 6 | **statsmodels ttost / pingouin tost** — https://statsmodels.org/dev/generated/statsmodels.stats.weightstats.ttost_ind.html; https://pingouin-stats.org/generated/pingouin.tost.html | КВ4 | не проверено на GitHub | не проверено | Python-зависимость; эквивалентность в PREREG | Готовый TOST вместо самописного | Знак, мощность и бутстреп не исследованы; центрирование интервалов для M4 не покрывают |
| 7 | **Andrews et al. Python-порт** (JerryLiuMY/Winners) | КВ2 | не проверено | не проверено | Не брать как зависимость; идея поправки | Поправка на отбор, если понадобится | Репозиторий не открыт; статус не проверен |
| 8 | **promptfoo** — https://github.com/promptfoo/promptfoo | КВ5 | не проверено на странице (в выдаче) | не проверено | Не рекомендую для Python-проекта Neu | — | Стек npm; LLM-оценщики по умолчанию |
| 9 | **lm-evaluation-harness** — https://github.com/EleutherAI/lm-evaluation-harness | КВ5 | не проверено на странице | v0.4.7 (Zenodo, выдача) | Не рекомендую | — | Бенчмарки, без правды от кода |
| 10 | **HELM** — https://github.com/stanford-crfm/helm | КВ5 | не проверено | maintenance mode с 01.06.2026 (README в выдаче) | Не брать | — | Режим поддержки |

Не брать: `judges` (архив, см. предыдущую записку); calibrated-selective-classification (не для LLM); judgecal, judicator, judgekit, calikit, Typed Evals, AWS calibrated-agent-evaluation — только сниппеты, активность не видна; проверить, если понадобится калибровка судьи.

---

## Активность с 05.11.2026 (дата просмотра: 10.12.2026)
- inspect_ai: PyPI «Released: Dec 9, 2026» — да (окно после 05.11.2026).
- mutmut: PyPI «Released: Dec 2, 2026» — да.
- Hypothesis, cosmic-ray, CJE, statsmodels, pingouin, lm-evaluation-harness, promptfoo, HELM: дата последнего коммита или релиза на страницах не показана — нет в прочитанном.

## Что не сделано и почему
- Лимит поисков и страниц превышен (около 22 вызовов против рекомендуемых ~15), поэтому КВ4 (знаковый тест, мощность, бутстреп) и КВ1 (сверка отчётов) не закрыты.
- Не проверено по коду ни один репозиторий. Не запускалось, не клонировалось.
- Не проверено, что уже реализовано в Neu для TOST, знакового теста и бутстрепа (поиск по репозиторию не делался; читались только первые строки девяти инструментов и `experiments/truth.py`).
- Веб-серверы MCP (bigdata, bio-research, lseg) не подключились; для этой задачи не нужны.

Вес опоры: страницы GitHub и PyPI, прочитанные сегодня через WebFetch — «проверено по странице» с оговоркой о модели-пересказчике; выдача WebSearch — «сниппет» (половина веса); статьи, которые не открыты (ESEM, arXiv 2512.11150, 2411.18569) — «по памяти» не ставлю, только «сниппет».
