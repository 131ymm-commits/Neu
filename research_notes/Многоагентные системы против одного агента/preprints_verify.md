# Сверка цифр, цитат и дат препринтов «многоагентные против одного агента»

Дата проверки: 10.12.2026. Исполнитель: Claude (агент сверки). Файлы предыдущих заметок не изменялись.

## Итог

- Полные тексты всех девяти препринтов получены через `tools/arxiv_text.py` (HTML и PDF, текст в `/tmp/claude-0/-home-user/e9007c53-a70b-570f-9ef4-2627c7c791ba/scratchpad/lit/<ID>/`). Даты v1 взяты из export API (поле `published`).
- Сверено 32 утверждения. Сходится: 22. Не сходится (с верным текстом): 9. Не найдено: 0. Одна строка по дате (2611.23283) оставлена без вердикта «не найдено»: источники согласны, но номер 2611 с датой октября 2026 — противоречие, которое источники не снимают.
- Главные поправки к предыдущим заметкам: (1) «debate reduces variance by 93%» у Fortuna & Bertalanič — в статье это dispersion, не variance; (2) «selection with a verifier shows systematic failures» у AIEMH — условный вывод из гипотезы, не эмпирический результат; (3) «74.4% versus 65.6%» у Nandi et al. — текст есть, но это не сравнение из таблицы, и отношение шансов в той же фразе расходится с §4.2; (4) «1.5–4.8× the tokens» у Nandi et al. — в таблице 1.4–4.7×; (5) «At equal cost, Single's score ...» у Lyu et al. стоит во введении (§1), а не в §3; (6) «partly fixes it» у Lyu et al. — в статье «recovers most of this gain», но только для GPT-5.6 Sol; (7) 2612.09314 — три автора, в заметке «1 автор».
- Вне задачи: поиск свежей литературы за пять недель и поиск репозиториев (второй и третий пункты слов автора 10.12) здесь не выполнялись.

## Статус чтения и даты

Статус «полный текст» для всех девяти: текст HTML и PDF скачан и проверен поиском и чтением фрагментов. Сплошного чтения каждой статьи не было; для каждой строки ниже указано место в файле.

| arXiv | Первоначальная версия v1 (export API, `published`) | Последняя версия (`updated`) | Версии | Статус чтения |
|---|---|---|---|---|
| 2611.17610 (PACE) | 2026-11-13 | 2026-11-22 | v1, v2 | полный текст |
| 2611.33893 (Lyu, Yin, Zhang) | 2026-11-25 | 2026-11-25 | v1 | полный текст |
| 2611.12953 (Nandi и др.) | 2026-11-07 | 2026-11-07 | v1 | полный текст |
| 2611.16315 (Fortuna, Bertalanič) | 2026-11-12 | 2026-11-12 | v1 | полный текст |
| 2612.09314 (Chen, Zhu, Zheng) | 2026-12-06 | 2026-12-06 | v1 | полный текст |
| 2612.11677 (Goel и др.) | 2026-12-07 | 2026-12-07 | v1 | полный текст |
| 2611.17052 (Zubeldia и др.) | 2026-11-12 | 2026-11-12 | v1 | полный текст |
| 2612.05742 (Wei и др.) | 2026-12-03 | 2026-12-05 | v1, v2 | полный текст |
| 2611.23283 (Li, Dam, Ahmed) | 2026-10-24 | 2026-10-24 | v1 | полный текст |

Какая версия текста у PACE и Wei et al. (v1 или v2), из извлечения не видно. Цитаты проверены по тексту, который отдала загрузка; сопоставления v1 и v2 не делалось.

Номера строк ниже — строки файлов `html.txt` (HTML) или `pdf.txt` (PDF) в папке загрузки, если не указано иное.

## Таблица сверки

Вердикты: «сходится», «не сходится» (верный текст дан), «не найдено».

### 2611.17610 — PACE (полный текст)

| № | Утверждение в заметке | Найденная формулировка (дословно) | Где | Вердикт | Комментарий |
|---|---|---|---|---|---|
| 1 | 516 конфигураций мульти-агентных систем, 9 исследований | «We audit 9 published studies.» (аннотация, html.txt стр. 41); «Across 9 studies comprising 516 unique multi-agent configurations …» (html.txt стр. 725) | аннотация; заключение | сходится | |
| 2 | Среднее −0.042 против бюджетно-согласованных баз | «Against sampled or budget-matched baselines the mean difference is $-0.042$» (html.txt стр. 41) | аннотация | сходится | Точная формулировка: «sampled or budget-matched» (категории B и C вместе). Во введении (стр. 65) сказано «sampled or resource-matched». |
| 3 | «not ahead» в 74% сравнений | «… with the multi-agent system not ahead in 74% of contrasts and a feasible baseline matching or beating it in 36%» (html.txt стр. 345) | раздел 4, результаты | сходится | Относится к объединённому пулу B/C. В таблице B.11 (стр. 4113) «352 (74%) / 122 (26%)». В приложении (стр. 1978) — «356 not ahead» для 516 конфигураций. Единица подсчёта (контраст или конфигурация) в тексте разная. |
| 4 | Дебаты против SC при равных токенах: −0.015 [−0.065, +0.035], n = 250, Table 3 | Table 3, строка H1: «MMLU-Pro: debate (S4) vs. frontier | −0.015 | [−0.065, +0.035] | … | 250 | 1.000» (стр. 508–515); текст: «the frontier gap of vanilla debate on MMLU-Pro is −0.015 (95% interval [−0.065, +0.035], n=250)» (стр. 542) | Table 3; раздел 6 | сходится | Сравнение — с изотоническим фронтиром SC при измеренных токенах, не с отдельным прогоном SC. Holm p = 1.000 (односторонний). |
| 5 | Unanimous-wrong 16.4% у дебатов против 2.4% у независимых выборок | «on the same MMLU-Pro logs, debate ends unanimous and wrong on 16.4% of items against 2.4% for five independent draws (ECE 0.271 vs. 0.079, Figure 3c)» (стр. 544) | раздел 6, текст к Figure 3 | сходится | Повторено в приложении F (стр. 5711). Выражение «five independent draws» точнее, чем «independent samples». |
| 6 | Split-view debate +0.073 [+0.024, +0.122], Holm p = 0.007 | Table 3, строка H2: «+0.073 | [+0.024, +0.122] | … | 200 | 0.007» (стр. 518–524); текст: «split-view debate exceeds the frontier of independent agents … by +0.073 ([+0.024, +0.122], n=200, Holm-adjusted p=0.007)» (стр. 542) | Table 3; раздел 6 | сходится | |
| 7 | «With shared evidence communication adds no information» | «With shared evidence communication adds no information (Proposition 3.1), and in the controlled experiment on MMLU-Pro (n = 250, debate −0.015, MoA −0.072) …» (`pdf.txt` стр. 789) | заключение (`pdf.txt`), рядом с Proposition 3.1 | сходится | Фразы нет в `html.txt`; в HTML-извлечении она пропала. Формулировка Proposition 3.1 в `html.txt` стр. 162: «No information gain under redundancy». |

### 2611.33893 — Lyu, Yin, Zhang (полный текст)

| № | Утверждение в заметке | Найденная формулировка (дословно) | Где | Вердикт | Комментарий |
|---|---|---|---|---|---|
| 8 | «At equal cost, Single's score is higher than or equal to Multi's» (§3) | «At equal cost, Single’s score is higher than or equal to Multi’s.» (`pdf.txt` стр. 147–148) | §1 Введение, `pdf.txt` стр. 147–148 | сходится | Фраза стоит во введении, не в §3. В §3 (`pdf.txt` стр. 379–380): «But at equal cost, Multi does not lead Single on either benchmark»; в Finding 1 (стр. 508): «at equal cost a single agent matches or beats them». |
| 9 | ProgramBench: Single 76.2 при $5.69; Multi 77.4 при $18.32 (Table 4) | Table 3 (`pdf.txt` стр. 391–400): «Final … 76.2 … 77.4», «Mean list-price cost (USD) … 5.69 … 18.32»; Table 4 (стр. 411–418), колонка GPT-5.6 Sol: «Final 76.2 77.4», «Mean list-price cost (USD) 5.69 18.32» | Table 3 и Table 4 | сходится | Числа в Table 4 повторены из Table 3 (в подписи Table 4 сказано: «The GPT-5.6 Sol columns repeat those of Table 3»). |
| 10 | Одиночный агент останавливается рано: 47% против 77% тестов на atlas | «On atlas, a hard ProgramBench task that rebuilds a database schema tool, a single GPT-5.6 Sol agent stops at 47% of the hidden tests, whereas with subagents it reaches 77%.» (`html.txt` стр. 81) | §3 (RQ2), `html.txt` стр. 81 | сходится | «with subagents» — в тексте без уточнения варианта Multi. |
| 11 | Одно предложение с самопроверкой отчасти исправляет это | Аннотация: «with GPT-5.6 Sol, telling a single agent in one sentence to probe the reference program first recovers most of this gain at a fraction of the cost» (`pdf.txt` стр. 19–21); §4 (`html.txt` стр. 525–527): «The sentence raises self-checking only with GPT-5.6 Sol, and only there does the score follow.» | аннотация; §4 | не сходится | Верный текст: «recovers most of this gain at a fraction of the cost» — только для GPT-5.6 Sol. Для GPT-6 и GPT-6.1 Sol эффекта нет (`html.txt` стр. 525–527). Слово «partly» в заметке занижает утверждение статьи. |

### 2611.12953 — Nandi и др. (полный текст)

| № | Утверждение в заметке | Найденная формулировка (дословно) | Где | Вердикт | Комментарий |
|---|---|---|---|---|---|
| 12 | FC 67.4 при 24.9k токенов; Orchestration-v2 75.6 при 117.3k токенов (Table 2) | Table 3 (стр. 282–290): «Baseline (FC) 67.4 24.9k (1.0) 24.0s (1.0)»; «Orchestration-v2 75.6 117.3k (4.7) 73.5s (3.1)». Table 2 (стр. 273–276), строка «Macro ± SE»: «67.4±7.7 … 75.6±6.3» | Table 2 — только TSR (макро), Table 3 — токены | не сходится | Верный текст: числа 67.4 и 75.6 есть и в Table 2 (макро-строка), и в Table 3; токены 24.9k и 117.3k — только в Table 3. Ссылка «Table 2» для токенов неверна. |
| 13 | Текст «74.4% versus 65.6%» — в какой работе и то же ли сравнение, что в таблице | «Orchestration-v2 is the one significant exception (74.4% versus 65.6%; odds ratio 1.78, p = 0.008), yet also the most token-expensive arm» (`pdf.txt` стр. 360–361) | раздел 4.5, вывод | сходится (цитата найдена в этой статье) | Не то же сравнение. В таблицах 2 и 3 — макро-средние 75.6 и 67.4 (по 13 SOP). Пары 74.4/65.6 в тексте не определены и в таблицах не видны. |
| 14 | Сравнение «74.4 vs 65.6» — то же, что в таблице (вопрос, поставленный заранее) | См. строку 13: таблица даёт 75.6 против 67.4 (макро, Table 2); в той же фразе — отношение шансов 1.78 и p = 0.008 | Table 2; `pdf.txt` стр. 360–361 | не сходится | Верный текст: в §4.2 и приложении отношение шансов для Orchestration-v2 против базы — «odds ratio 1.72, p = 0.007» (`pdf.txt` стр. 217; стр. 680–681). Значения 1.78/0.008 и 1.72/0.007 в статье расходятся между собой. |
| 15 | «1.5–4.8× the tokens» против коэффициентов таблицы | В разделе 4.5 и выводе: «non-baseline arm uses 1.5–4.8× the tokens and 2.5–5.9× the latency» (`pdf.txt` стр. 357–358). В введении и вводном резюме: «spends 1.4–4.7× the baseline’s tokens and 2.6–5.8× its latency» (`pdf.txt` стр. 313–314; стр. 67). В Table 3 коэффициенты токенов 1.4–4.7, латентности 2.6–5.8 | Table 3; введение; раздел 4.5 | не сходится | Верный текст: по Table 3 и введению — «1.4–4.7× … tokens» и «2.6–5.8× … latency». Значения 1.5–4.8 и 2.5–5.9 из раздела 4.5 в таблицах не видны, и статья сама их не расшифровывает. |

### 2611.16315 — Fortuna, Bertalanič (полный текст)

| № | Утверждение в заметке | Найденная формулировка (дословно) | Где | Вердикт | Комментарий |
|---|---|---|---|---|---|
| 16 | Debate снижает variance на 93%, но не ошибку по элементам | Аннотация: «Three rounds of debate reduce within-team dispersion by 93% and leave the item-level component unchanged» (`pdf.txt` стр. 31–32). В §6 (`pdf.txt` стр. 369): «the dispersion D falls from 0.211 to 0.014 OOM (−93%)»; стр. 370–371: «The within-team variance W … falls by a median −20%» | аннотация; §6 | не сходится | Верный текст: 93% относится к dispersion (D), не к variance. Дисперсия внутри команды (W) падает на медиану −20%. |
| 17 | «…но не per-item error» | «The item-level component is unchanged: A is 2.64 OOM at round 1 and 2.64 OOM at round 3, a median change in A of −0.9%» (`pdf.txt` стр. 372–374) | §6 | сходится | «per-item error» — перифраз «item-level component» (A). Полная ошибка команды падает с 2.281 до 2.233 OOM, около 2.1% (стр. 374–375) — это тоже нужно помнить. |
| 18 | «Revision without peers attains the same small gain» | Аннотация: «revision without peers attains the same small gain» (`pdf.txt` стр. 32). §6 (стр. 395–402): «On realFP team error changes from round 1 to round 3 by −0.029 [−0.043, −0.015] OOM under self-revision and by −0.021 [−0.033, −0.010] with peers; at round 3 the difference, +0.008 [−0.002, +0.017], favours self-revision without excluding zero» | аннотация; §6 | сходится | Есть и оговорка: разность +0.008 смещена в сторону самопересмотра и доверительный интервал пересекает ноль. |
| 19 | Медианное снижение ошибки команды из 30 агентов — 1.7% | «Teams of thirty therefore reduce a single agent’s error by a median 1.7% (at most 5.4%)» (`pdf.txt` стр. 25–27); в §6 (стр. 334): «Teams of thirty reduce single-agent error by a median 1.7% and at most 5.4%» | аннотация; §6 | сходится | Команды — реальные (15 моделей), не 30 независимых одинаковых агентов. Разность с «draws unbiased and independent», 74–79%, — в той же аннотации. |

### 2612.09314 — Chen, Zhu, Zheng (полный текст)

| № | Утверждение в заметке | Найденная формулировка (дословно) | Где | Вердикт | Комментарий |
|---|---|---|---|---|---|
| 20 | «Equal-budget ladder» | «applying the equal-budget ladder to 45,471 episodes of software work by 463 developers» (`pdf.txt` стр. 25–26) | аннотация | сходится | |
| 21 | 45 471 эпизод | «It holds 45,471 episodes from 5,719 sessions of 463 developers in 513 repositories.» (раздел данных; `html.txt` стр. 395) | аннотация; раздел данных | сходится | |
| 22 | Делегированные эпизоды дают около пятой части меньше сообщений об ошибках | «Delegated episodes draw about a fifth fewer failure reports than comparable solo episodes.» (`pdf.txt` стр. 27) | аннотация | не сходится | Верный текст: «failure reports», в тексте — сообщения о сбое (developer messages), а не «error reports». Количественно: −1.8 процентного пункта при среднем 8.8%, это 20% (`html.txt` стр. 586). |
| 23 | Одиночный агент, которого просят повторить, решает больше задач ценой одной делегированной попытки | «a lone agent that the developer asks again resolves more tasks at the estimated cost of one delegated attempt» (`pdf.txt` стр. 30–32) | аннотация | сходится | В разделе 5.5 (`html.txt` стр. 741–742): «Task starts that the agent begins alone, scored through two attempts, are resolved 3.9 percentage points more often than starts with one delegated attempt». Точка безубыточности — 1.36 одиночной попытки (стр. 728). Сравнение — полевое, исход — следующее сообщение разработчика. |

### 2612.11677 — Goel, Jagadeesan, Kearns, Pi, Roth (полный текст)

| № | Утверждение в заметке | Найденная формулировка (дословно) | Где | Вердикт | Комментарий |
|---|---|---|---|---|---|
| 24 | Без арбитража ансамбли почти не превосходят фронтир | Аннотация: «…simple ensembling methods that respect a given per-query inference budget should yield little improvement over the single-model cost–performance frontier at that budget» (`pdf.txt` стр. 15–18) — это гипотеза AIEMH. Эмпирика: «We observe small arbitrage gaps» (`pdf.txt` стр. 32); §1 (стр. 212–213): «measured arbitrage gaps are modest even when ensembles are chosen in hindsight» | аннотация; §1 | не сходится | Слово «без арбитража» в статье — не термин. Верный текст: гипотеза AIEMH и наблюдаемые «small arbitrage gaps» на пяти снимках MMLU. |
| 25 | Выбор с верификатором показывает систематические сбои | Аннотация: «A lack of arbitrage opportunities using selection with a reliable verifier or judge forces high rates of systemic failure in which all models err on nearly the same queries.» (`pdf.txt` стр. 22–27). Раздел 5.2 (стр. 1170 и далее) — Proposition 5.3, условный вывод | аннотация; раздел 5.2; раздел 6 | не сходится | Это условный вывод из гипотезы: «a lack of arbitrage … forces …». Эмпирический раздел 6 (стр. 1163 и далее) проверяет голосование (unanimous correction) и маршрутизацию (router by supercategory, by subject); выбор по верификатору в §6 не проверен. |

### 2611.17052 — Zubeldia и др. (полный текст)

| № | Утверждение в заметке | Найденная формулировка (дословно) | Где | Вердикт | Комментарий |
|---|---|---|---|---|---|
| 26 | 357 внедрённых ошибок в 30 статьях | «…two corpora of 15 recent arXiv preprints each, one in astrophysics and one in machine learning (ML), injecting a total of 357 errors» (`html.txt` стр. 33–34) | аннотация | сходится | |
| 27 | Против лучшей одиночной LLM: +9.3 пп в астрофизике (значимо), −4.4 пп в ML (незначимо) | «…S KEPTHICAL is +9.3 pp on astrophysics (significant) and −4.4 pp on ML (not significant).» (`html.txt` стр. 528–531, раздел 3.1). Лучшая одиночная — structured GPT-5.5 (там же). Таблица 9 (`pdf.txt` стр. 1715 и 1724): «S KEPTHICAL vs GPT-5.5, structured … +9.3 (0.001)» и «−4.4 (0.107)» | раздел 3.1; Таблица 9 | сходится | |
| 28 | Сравнения не выровнены по мощности («not capacity-matched») | «The comparisons involving S KEPTHICAL are not capacity-matched: it uses more calls and three providers, and we did not run a same-provider ensemble of equal cost …» (`pdf.txt` стр. 662) и «none of these comparisons is a capacity-matched ablation of S KEPTHICAL» (`pdf.txt` стр. 185–186) | раздел 4 (ограничения) | сходится | В оригинале написано «S KEPTHICAL» (капитель), в заметке — «SKEPTHICAL». |

### 2612.05742 — Wei и др. (полный текст)

| № | Утверждение в заметке | Найденная формулировка (дословно) | Где | Вердикт | Комментарий |
|---|---|---|---|---|---|
| 29 | Панели LLM равны 2.4–3.0 людям по эффективной силе | «Yet eight LLMs score papers only as well as 2.4–3.0 humans.» (аннотация, `html.txt` стр. 44–45); подпись к Figure 1: «eight LLMs provide the effective scoring power of only 3.0 humans on earlier venues and 2.4 on recent venues» (стр. 50–52) | аннотация; Figure 1 | сходится | |
| 30 | Корреляция ошибок в 2–4 раза выше, чем у людей | «…and their scoring errors are two to four times more correlated than human reviewers’» (аннотация, `html.txt` стр. 47–49) | аннотация | сходится | |
| 31 | 32–46% меняют оценки после обсуждения | «32–46% adjust their ratings (compared to only 2–4% in a plain revision), halving the spread of scores across members (Table 2).» (`html.txt` стр. 350–352); Table 2, колонка «Changed (%)»: 40, 32, 42, 46, 33, 35 | раздел 3.2; Table 2 | сходится | Сравнение с обычным пересмотром (plain revision). |

### 2611.23283 — Li, Dam, Ahmed (полный текст)

| № | Утверждение в заметке | Найденная формулировка (дословно) | Где | Вердикт | Комментарий |
|---|---|---|---|---|---|
| 32 | Дата — 24 октября 2026 (конфликт с префиксом 2611) | Страница arXiv: «Submitted on 24 Oct 2026» и `citation_date` = 2026/10/24 (`abs.html`). Export API: `published` 2026-10-24T00:15:37Z. Шапка PDF: «arXiv:2611.23283v1 [cs.SE] 24 Oct 2026» | `abs.html`; API; `pdf.txt` стр. 1 | сходится | Все три источника дают 24.10.2026 — дата не разнится между ними. Префикс 2611 при этой дате не объяснён: источники не дают причины, и я её не угадываю. По дате работа вне пятинедельного окна. |
| 33 | Главный вывод: одиночный агент, как правило, не хуже многоагентного | «Surprisingly, our results show that SA approaches perform comparably to—and sometimes outperform—MA systems, despite their simpler design.» (`pdf.txt`, аннотация, стр. 10–22) | аннотация | сходится | Задача — автоматический code review (RCG и CR, cs.SE), а не общая генерация кода. Сравнение по стоимости есть (§3.2, §4.3, токены по GPT-4o-mini), но бюджетное выравнивание я не проверял. |

## Дополнительно: цитаты из `preprints_matched_budget.md`, которые сверены по ходу

| Цитата в заметке | Вердикт | Где в статье | Комментарий |
|---|---|---|---|
| PACE: «With shared evidence communication adds no information (Proposition 3.1)» | сходится | `pdf.txt` стр. 789 | Ссылка «§6» в заметке — не проверена; в тексте фраза стоит рядом с PACE-Minimum, не в разделе 6. |
| Lyu: «On ProgramBench, the gain is concentrated on hard tasks. On NL2Repo, it is not» — «[Lyu et al., §3]» | сходится | §1 Введение, `pdf.txt` стр. 147–149 | Фраза во введении, не в §3. Полностью: «…On NL2Repo, it is not, possibly because NL2Repo provides no reference program against which the extra checks of subagents can be run.» Оговорка о причине в заметке пропущена. |
| Lyu: «Single leads both multi-agent setups at almost every budget on NL2Repo, where the agent has only a written specification» | сходится | §3, «At equal cost», `pdf.txt` стр. 430–431 | |
| Lyu, RQ3: «The fresh sessions make faster early progress in every comparison» — «[аннотация]» | сходится | аннотация, `pdf.txt` стр. 25 | |
| Lyu: «recovers most of this gain at a fraction of the cost» | сходится | аннотация, `pdf.txt` стр. 19–21 | Относится только к GPT-5.6 Sol (см. строку 11). |
| Lyu, введение: «Anthropic reports that token usage alone explains 80% …» | сходится (как цитата из Lyu) | §1, `pdf.txt` стр. 44–45 | Сам отчёт Anthropic не сверялся: это ссылка Lyu на [1]. |
| Lyu: «at 2.6 to 3.8 times the cost of a single agent» | сходится | аннотация и §1 (`pdf.txt` стр. 147) | В §3 (`pdf.txt` стр. 378) для Multi (Same) — «2.6 to 3.2 times», 3.8 — для NL2Repo в Table 3. |
| Nandi: «There is no universal best architecture: the right choice is SOP-dependent» | сходится | `pdf.txt` стр. 368–369 | |
| Fortuna: «with peers D falls from 0.221 to 0.048 OOM, whereas under self-revision it rises to 0.427» | сходится | §6, `pdf.txt` стр. 398–399 | |
| Fortuna: «Mixing five models of similar accuracy reduces error by 6.6%» | сходится | аннотация, `pdf.txt` стр. 32–33 | |
| AIEMH: «forces high rates of systemic failure in which all models err on nearly the same queries» | сходится (как цитата), но условно | аннотация | См. строку 25: это условный вывод. |
| 2612.09314: «a lone agent that the developer asks again resolves more tasks at the estimated cost of one delegated attempt» | сходится | аннотация | См. строку 23. |

## Расхождения в предыдущих заметках (для исправления, файлы не изменены)

1. `preprints_matched_budget.md`, строка 28: «2612.09314 (1 автор)». В export API и в шапке статьи три автора: Chen, Zihan; Zhu, Di; Zheng, Lei Nico. Исправить на «3 авт.».
2. `preprints_matched_budget.md`, строки 76–77: «Полного текста 2612.09314 нет: только аннотация» и «Полного текста AIEMH (2612.11677) в этой сессии нет». Устарело: полные тексты обоих получены 10.12.2026 (HTML и PDF). Статус этих двух работ — «полный текст».
3. `preprints_matched_budget.md`, строка 91: Lyu, «[§3]» — фраза стоит во введении (§1). Строка 94 (§3) — верна.
4. `preprints_matched_budget.md`, строка 196: «arxiv_text.py вернул код 1 („папка не пуста“)». Это ошибка работы с папкой, а не недоступность статьи: файлы PACE загружены и проверены.
5. Расхождение внутри Nandi et al.: отношение шансов 1.78 и p = 0.008 (`pdf.txt` стр. 361) против 1.72 и p = 0.007 (стр. 217; 680–681). Тот, кто брал «74.4% versus 65.6%», должен указывать, какой из двух расчётов он имеет в виду.
6. Внутреннее расхождение в PACE: «352 (74%) / 122 (26%)» (Table B.11) и «356 not ahead» (приложение, стр. 1978) — разные единицы. Не сверял, какая верна для 516 конфигураций; в заметках не смешивать.
7. Внутреннее расхождение в Nandi et al.: ratio 1.4–4.7 (введение, Table 3) против 1.5–4.8 (раздел 4.5). Latency 2.6–5.8 против 2.5–5.9.
8. Заметка `reviewer_committees.md` и `preprints_matched_budget.md` дают для 2611.23283 дату «24 Oct 2026» и отмечают, что работа вне окна. Это подтверждено всеми тремя источниками. Префикс 2611 при этой дате остаётся без объяснения.

## Пробелы

- Сплошного чтения статей не было; проверка — поиск по тексту и чтение фрагментов, каждая цитата находится по строке. Если нужна полная уверенность в «нет»-утверждениях (не найдено нигде в тексте), это поиск по `html.txt` и `pdf.txt`, а не сверка по всей статье.
- Не проверены ни affiliations (UIUC, Amazon, Ljubljana, Cambridge и т. п.), ни автор «Mohammadabadi» (один автор у PACE — по API верно).
- Не сверялись v1 и v2 PACE и Wei et al. отдельно: цитаты взяты из текста, который отдала загрузка.
- Внешние источники, на которые ссылаются статьи (Anthropic, Gloaguen и т. п.), не открывались.
- Поиск свежей литературы за пять недель и поиск репозиториев — не выполнялись (вне этой задачи).
