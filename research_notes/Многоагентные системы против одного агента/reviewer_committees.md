# Комитет рецензентов-LLM против одного рецензента при равном бюджете: заметки для постановки

Окно: 2026-11-05 — 2026-12-10 включительно. Даты проверены по самим страницам arXiv (блок «Submitted on» в abs-странице и `versions` из `arxiv_text.py`). Старые работы — только в разделе «До окна (контекст)», не больше пяти.
Тексты: полные тексты скачаны в `/tmp/claude-0/-home-user/e9007c53-a70b-570f-9ef4-2627c7c791ba/scratchpad/lit/<arXiv ID>/` (файлы `pdf.txt`, `abs.html`).

Статусы чтения: «полный текст», «аннотация», «сниппет», «по памяти». Нигде не повышал статус.

---

## Итог одним абзацем

В окне найдено три работы, которые прямо касаются вопроса, и все три читаны целиком: NeurIPS-препринт по аудиту AI-рецензентов с инъецированными ошибками (2611.17052, 12 ноября 2026), препринт о мультимодельных панелях рецензентов на реальных статьях ML-конференций (2612.05742, 3 декабря 2026) и препринт о бюджетной сверке multi-agent и greedy-стратегий (2611.17610, 13 ноября 2026). Ни одна из них не сравнивает комитет с одним рецензентом при строго равном бюджете. Первая прямо пишет, что её сравнения «not capacity-matched». Вторая показывает, что панели LLM дают мало независимых голосов, а диалог усиливает конформизм без роста точности. Третья в контролируемом эксперименте на одной малой открытой модели не находит преимущества дебатов над самосогласованностью при равных токенах. Прямого ответа «комитет находит больше настоящих ошибок при равной цене» в окне я не нашёл. Это значит «нет в прочитанном», а не доказательство отрицательного результата.

---

## Ключевые вопросы

### 1. Находят ли комитеты, жюри или дебаты больше настоящих ошибок, чем один рецензент при равной цене?

#### Takeaway
Прямого сравнения при равной цене в окне нет. Ближайшее (2611.17052) — многоагентный SKEPTHICAL сильнее лучшего одиночного LLM на астрофизическом корпусе (+9.3 pp, значимо) и не сильнее на ML (−4.4 pp, незначимо), но он не выровнен по цене и использует три провайдера. В контролируемом эксперименте с одной моделью дебаты не превышают частоту самосогласованности при равных токенах (2611.17610).

#### Cited Findings

**2611.17052 (полный текст; Submitted 12 Nov 2026)** — Zubeldia et al., «Auditing AI peer reviewers: a benchmark on real scientific papers», cs.CL. Ссылка: https://arxiv.org/abs/2611.17052
- Два корпуса по 15 препринтов arXiv (астрофизика и ML), всего «injecting a total of 357 errors»; «twelve reviewer systems: six single-LLM reviewers, two Claude Code configurations, three publicly available reviewers, and SKEPTHICAL» (аннотация).
- Итоговая детекция, астрофизика: «The two highest totals on each corpus belong to SKEPTHICAL and structured GPT-5.5: 70.6 ± 6.2 and 61.3 ± 6.6 %, respectively, on astrophysics, a significant difference; and 76.7 ± 5.6 and 81.1 ± 5.3 % on ML, where the difference is not significant» (раздел 3.1).
- Относительно лучшего одиночного LLM: «SKEPTHICAL is +9.3 pp on astrophysics (significant) and −4.4 pp on ML (not significant)» (раздел 3.1).
- Относительно краткого структурного GPT-5.5 (Приложение H): «reaches 68.9 % on astrophysics and 76.1 % on ML, the margin is +1.7 and +0.6 pp, neither significant» (раздел 3.1).
- Лестница «один вызов → Claude Code → SKEPTHICAL» при фиксированном структурном промпте: «takes detection from 53.3 to 61.0 to 70.6 % on astrophysics and from 72.2 to 73.3 to 76.7 % on ML» (раздел 3.1).
- Стоимость (Таблица 12, астрофизика, «USD per paper» = стоимость корпуса / 60 рецензий): SKEPTHICAL — «145», «2.41», «∼ 24 min»; одиночный LLM структурный — «33», «0.55», «∼ 2 min»; одиночный LLM свободный — «27», «0.45», «∼ 1 min»; Claude Code структурный — «104», «1.73», «8.7 min» (подписка, пересчёт по API). Текст: «the per-paper cost spread across hosted-API systems is roughly sevenfold ($0.34 to $2.41)» (Приложение M).
- Признание: «The comparisons involving SKEPTHICAL are not capacity-matched: it uses more calls and three providers, and we did not run a same-provider ensemble of equal cost, so its gains cannot be attributed to the pipeline design alone» (раздел 4, Ограничения).
- Кросс-провайдерный эффект: «SKEPTHICAL uses models from all three providers, so its margin over any single-provider system mixes the effect of the pipeline with that of cross-provider ensembling» (раздел 2.1).

**2612.05742 (полный текст; Submitted 3 Dec 2026, v2 5 Dec 2026)** — Wei, Ruan, Jiang, Lan, Mueller, «Second Opinions or Echoes? Measuring Shared Errors Across LLM Peer Review Stages». Ссылка: https://arxiv.org/abs/2612.05742
- Панели до восьми LLM из разных семейств против записанных человеческих оценок, 1 404 заявки шести ML-конференций (2021–2025), аннотация.
- Сила панели: «eight LLMs score papers only as well as 2.4–3.0 humans» (аннотация). В тексте: «a single LLM matches an individual human reviewer, each additional LLM adds less value: eight LLMs provide the effective scoring power of only 3.0 humans on earlier venues and 2.4 on recent ones» (подпись к Рис. 1).
- Пропущенные слабости: «Even pooled, they miss 33–47% of human-raised weaknesses» (аннотация).
- Одиночный LLM против восьми: «a single LLM misses 60% (vs. 80%)» и «eight pooled LLM reviews still miss 19% (vs. 47% of non-AC-repeated weaknesses)» — парентезы в тексте относятся к слабостям, не повторённым председателем (AC); это моё чтение абзаца, таблица 7 его не подтверждает однозначно (см. Пробелы).
- Одиночный человек против трёх людей: «one to three LLMs miss slightly fewer weaknesses of a held-out human reviewer than equally sized human committees (59% vs. 62% at three)» (раздел 2, Table 6 и текст).
- Корреляция ошибок: «pairwise error correlation across models ranges from 0.36 to 0.62 across all six venues, two to four times higher than between pairs of human reviewers» (раздел 2.1).
- Дискуссия: «32–46% adjust their ratings (compared to only 2–4% in a plain revision), halving the spread of scores across members» (Table 2 и текст раздела 3).
- «after a single discussion round, two different model families in a panel become as correlated as a single model run twice (0.72 vs. 0.72 ...)» (раздел 3, Table 11).

**2611.17610 PACE (полный текст; Submitted 13 Nov 2026, v2 22 Nov 2026)** — Mohammadabadi, «PACE: More Agents, More Samples, or More Thinking? Untangling Coordination, Ensembling, and Test-Time Compute in Multi-Agent LLMs». Ссылка: https://arxiv.org/abs/2611.17610
- Аудит 9 опубликованных исследований: «the sampling gap, by which the sampled baseline lowers the multi-agent difference, averages −0.036 with studies weighted equally (negative in 64 cells), and 53 of the 123 paired contrasts that beat a greedy pass become nonpositive against the sampled baseline» (аннотация).
- Контролируемый эксперимент, модель llama3.1:8b (один малый открытый вес; «uses one small open-weight model», раздел 6): «debate −0.015» относительно частоты самосогласованности на MMLU-Pro, 95% интервал «[−0.065, +0.035]», n = 250 (таблица H1).
- Дебаты на том же MMLU-Pro: «debate ends unanimous and wrong on 16.4% of items against 2.4% for five independent draws (ECE 0.271 vs. 0.079)» (раздел 6).
- Hidden Profile, разделённые данные: «split-view debate ... +0.073 ([+0.024, +0.122], n = 200, Holm-adjusted p = 0.007)» относительно частоты пяти видов с голосованием; но «trails content-mismatched placebo debate» (0.248 при 34 819 токенах против 0.182 при 23 604) — то есть часть эффекта даёт не коммуникация, а объём (раздел 6).
- Расходы: «vanilla debate on MMLU-Pro uses 19,571 tokens, equal to about 22 pool samples of 874 tokens»; «the standalone 16-sample pool at 13,982 tokens» (раздел 6). Цена определена как «the prompt and completion tokens» (раздел 6).

**2611.23283 — вне окна по дате, см. «До окна (контекст)»** (Li, Dam, Ahmed, «When Single Agent Is Enough»): там нет инъецированных ошибок и не измеряется recall, но есть сравнение стоимости в токенах.

**2611.40719 (полный текст; Submitted 30 Nov 2026)** — He et al., «When Agreement Hides Disagreement: Are We Evaluating LLM Judges Fairly?». Ссылка: https://arxiv.org/abs/2611.40719
- Не о комитетах, а о том, как судить о судье: «the best judges reported by the original studies score below the matched human baseline overall» (аннотация). Это методический указатель для ground truth (см. Вопрос 2).

#### Inferences
- По имеющимся данным, выигрыш многоагентной системы в окне связан с инструментами, которые проверяют факты (компьютерная алгебра, код, поиск цитат), а не с числом голосов. В 2611.17052 рост на астрофизике объясняется численностью и цитированием, а не ансамблем (раздел 3.1).
- Ни в одной работе окна не сохранён бюджет одного рецензента с K независимыми выборками и одновременно сравнение с комитетом: это нужная для постановки пустая клетка.

#### Gaps
- Сравнения комитета с одним рецензентом при равных токенах или вызовах (с самосогласованием K выборок) в окне не найдено.
- Работа cs.SE о code review агентах с инъецированными багами в окне не найдена. Поиск «multi-agent code review injected bugs» дал 2611.23283 (вне окна) и вендорские тексты (сниппеты).
- GitHub ReviewBench: блог `blog.github.com` недоступен из сессии (ENOTFOUND, домен не разрешён). Цифры только из сниппета поиска: «addressed rate (precision) rose 8.0%, recall rose 13.6%, and comment volume rose 61%» — **сниппет**, дата не проверена, в окне не подтверждено.

---

### 2. Как определяется истина (ground truth) и как учитываются ошибки, которых никто не нашёл?

#### Takeaway
Три способа: инъекция известных ошибок (2611.17052), ошибки, отмеченные людьми в настоящих рецензиях (2612.05742), и эталон из известных ответов в задачах с правильным ответом (2611.17610). Ни один не измеряет recall по естественным ошибкам, которые никто не нашёл; это ограничение каждый из авторов признаёт.

#### Cited Findings

**2611.17052 — инъекция.** «injects objective, localisable errors of four types (general issues, mathematics, numerics, citations) at three severity levels into real papers» (аннотация). Инъекция в LaTeX-исходник; «four versions are reviewed: one clean copy (used to assess false positives) and three» (раздел 2). Адъюдикация: «cross-family LLM panel (Anthropic + OpenAI + Google) ... with additional mechanical verifiers for mathematics and numerics» (раздел 1). Ограничение: «Due to resource constraints, the blinded human check covers just one paper and detection only» (раздел 4). Ошибки в одной копии: «each injected copy carries four errors, and a blatant one might draw attention away from a subtle one» (раздел 4); тест «the most direct test would place each injected error in a copy of its own, which requires 12 injected copies per paper» не проведён из-за стоимости (Приложение K).

**2612.05742 — ошибки, отмеченные людьми.** Эталон — «human-raised weaknesses», извлечённые из настоящих человеческих рецензий; сопоставление с панелью делают три LLM-судьи «(two-of-three majority rule)», раздел 2. Оценки эталона — средние человеческих баллов после калибровки. Пропуск считается по судьям LLM, то есть сам эталон частично LLM-размечен.

**2611.17610 — эталон известных ответов.** MMLU-Pro и Hidden Profile с известными правильными ответами; истина — правильный вариант; метрика — точность и «gap to the self-consistency frontier».

**2611.23283 (вне окна) — CuRev.** Эталон — человеческий комментарий и исправленный человеком патч; метрики LLM-судьи: «Validity», «Accuracy», «Relevance» (1–10). То есть эталон — не «ошибка найдена», а «комментарий валиден/совпадает».

**2611.40719 — пулы людей.** «the common practice in SE studies is to combine human ratings for each software artifact into a single value, which we call the pooled label» (раздел 1). Это ловушка для любого эталона: единый ответ скрывает разногласие людей.

#### Inferences
- Для постановки «комитет против одного на реальных старых черновиках» естественный эталон — ошибки, найденные позже (как в задаче). Такой эталон даёт recall только по найденным ошибкам. Неизвестная доля — не измеряется, её надо задавать как предел или проверять контрольными инъекциями.
- Поскольку в 2611.17052 и 2612.05742 сопоставление делают LLM-судьи, нужна вторая, независимая проверка сопоставления (человеком на выборке или механической проверкой), иначе результат зависит от судьи.

#### Gaps
- Нет работы, где эталон — только естественные ошибки старых черновиков, найденные позже, с оценкой скрытого recall. В окне такой не найдено.
- Снимок из другого поиска (сниппет, 2505.11855, вне окна): на реальных ошибках из errata/ретракций LLM дают малый recall. Это сниппет, не полный текст; в окно не входит.

---

### 3. Разнообразие рецензентов (разные модели или персоны) против копий одной модели; эффект видимости чужого вывода

#### Takeaway
В окне есть количественное указание: разные семейства моделей в панели сильно коррелируют ошибками, а диалог после одного раунда почти выравнивает их. Расширение панели по семействам помогает в основном потому, что добавленные модели сильнее, а не из-за разнообразия (2612.05742, G2).

#### Cited Findings

**2612.05742:**
- «Expanding a panel across more model families improved performance largely because the added models were individually stronger. In fact, error correlations increased (Table 20), and at equal panel size stronger models ...» (раздел 5, G2, текст обрезан в моём чтении; полный ответ — в Table 20).
- Таблица 3: «Most remedies partly meet their aims, but only more model families improve on the panel's independent scores» (подпись).
- Конформизм: «Discussion induces conformity without improving accuracy» (раздел 3, Table 2).
- Для людей: «human reviewers retain 90% of their initial score spread with only a +0.07 rise in error correlation across the entire rebuttal and discussion period, whereas LLM panels retain only 51% in a single round and raise error correlation more than three times as much (+0.24; Appendix G)» (раздел 3).
- Ограничивающие ремедии (Таблица 3): «No discussion» — «Yes (vs. discussion)» снижает конформизм; «Restricted discussion» — «Partly (errors still become more correlated, though less than in full discussion)».
- «restrictions mitigate only one-third to one-half of the discussion-induced rise in error correlation» (раздел 5).

**2611.17610 (PACE):** Формальное утверждение: «Proposition 3.2 (Conformity-to-truth threshold). ... A debate beats the token-equated sample frontier only if its per-agent accuracy clears a hurdle that grows ...» (раздел 3; точный текст — в Приложении). Эмпирически — раздел 6 выше: дебаты дают unanimous-wrong 16.4% против 2.4% у независимых выборок.

**2611.17052:** Межсемейственное смещение судей: «The choice of model has the largest impact on detection rate: given the same prompt, three frontier LLMs differ by about 50 percentage points in total detection on both corpora» (аннотация). Проверка самопредпочтения судьи (Приложение E, Таблица 7): тест проведён; подробных чисел в моём чтении нет (см. Пробелы).

**Старое, контекст (Verga et al. 2024, аннотация):** «a PoLL composed of a larger number of smaller models outperforms a single large judge, exhibits less intra-model bias» (2404.18796, аннотация).

#### Inferences
- Разнообразие моделей снижает корреляцию ошибок, но в 2612.05742 это не удалось подтвердить при равной силе моделей: эффект разнообразия смешан с эффектом силы. Значит, в постановке нужен контроль «равная сила»: ансамбль из одной сильной модели с разными персонами против ансамбля из разных моделей той же силы.
- Персоны одной модели: в окне прямых данных нет. Снимок из поиска (AgentReview, 2406.12708, 2024) говорит о сужении разброса оценок после дискуссии, но текст не читан (статус «сниппет»).

#### Gaps
- Прямого эксперимента «персоны одной модели против разных моделей при равной стоимости» в окне не найдено.
- Конформизм «видимости чужого вывода» есть для LLM-панелей в 2612.05742; для систем «комитет + координатор» в code review — нет.

---

### 4. Какой наблюдаемый показатель лучше всего отделяет «комитет помогает» от «лишние токены помогают»?

#### Takeaway
Лучший кандидат — прирост комитета над самосогласованием той же стоимости (frontier gap, PACE), плюс разложение изменений после диалога на «к истине» и «от истины». Одно только сравнение с одним рецензентом не отделяет эффект от бюджета, это подтверждается 2611.17610 (разрыв −0.036 при sampled-baseline).

#### Cited Findings
- 2611.17610: «gap to the self-consistency frontier at equal measured tokens with its 95% paired bootstrap» — основная метрика, таблица 3 (H1–H4), «Holm family» для поправки.
- 2611.17610: «the frontier gap ... no ordering of debate and self-consistency at equal tokens» (раздел 6, Proposition 3.1).
- 2612.05742: «Misjudg. growth» — «score shift per unit of initial overrating (positive values mean overrated papers drop less and underrated papers ...)» (Таблица 2) — доля изменений, которые движутся к истине относительно ошибки.
- 2611.17052: «the sampling gap» и «Claude Code improves ... in mathematics and numerics detection» — различие «инструменты против вызовов модели» по типам ошибок (раздел 3.1).

#### Inferences (мои, не проверены экспериментом)
1. Главный наблюдаемый: разность верной детекции комитета и «лучших K независимых одиночных рецензий» при одинаковом числе токенов (frontier gap), с парным бутстрепом по статьям. Ничья → «лишние токены».
2. Второй: доля изменений оценок/вердиктов после диалога, которые переводят ответ к истине, против тех, что уводят от неё (в 2612.05742 изменения есть, но без направления к истине — сильный разрыв, которого сейчас нет).
3. Третий: корреляция ошибок в независимых первых ответах членов комитета. Если она высокая, голоса не независимы, и большинство не добавляет информации (2612.05742, 2611.40719).

---

## Дизайн: что уже выяснено, что повторить

| Признак | 2611.17052 | 2612.05742 | 2611.17610 |
|---|---|---|---|
| Статус | полный текст | полный текст | полный текст |
| Дата (проверено на странице) | 12 Nov 2026 | 3 Dec 2026 | 13 Nov 2026 |
| Задача | поиск инъецированных ошибок в статьях | оценки и слабости по человеческим рецензиям | ответы на MMLU-Pro и Hidden Profile |
| Эталон | инъекция, 357 ошибок | извлечённые человеческие слабости | известный ответ |
| Комитет | SKEPTHICAL, 4 модуля, 3 провайдера | панели до 8 LLM, 6 средств | дебаты, MoA, пул |
| Одиночная база | 6 одиночных LLM, Claude Code | одна LLM (отдельно) | самосогласованность K выборок |
| Выровнено по цене | нет (признано) | нет (панель растёт в размере) | да, по токенам (основная метрика) |
| Повтор | 15+15 статей, 1 день | 1 404 заявки, 6 конференций | одна малая модель, 250 / 200 вопросов |

---

## Ловушки (pitfalls) для постановки

1. **Не выровнен бюджет.** 2611.17052 это признаёт. Сравнивать по числу вызовов — недостаточно: 2611.17610 показывает, что без выравнивания по токенам разница почти полностью исчезает.
2. **Токены нельзя надёжно выровнять через API.** Из сниппета (secondary, не читан): API-бюджеты не всегда ограничивают рассуждения; статус «сниппет». Нужно мерить токены, а не задавать.
3. **Эталон судят LLM.** В 2611.17052 и 2612.05742 сопоставление делают LLM-судьи; нужна независимая проверка (человек на выборке, механическая проверка для математики и чисел).
4. **Смешение «сильнее модель» и «разнообразие».** 2612.05742 (G2) показывает, что рост панели по семействам совпадает с ростом силы моделей. Нужен контроль по силе.
5. **Пул меток скрывает разногласие** (2611.40719). Вести эталон с разбивкой по согласию людей.
6. **Инъекции и естественные ошибки не эквивалентны.** Инъекции в 2611.17052 — «objective, localisable» — дают завышенный recall по сравнению с естественными ошибками (это предупреждение есть в аннотации 2611.17052 и в разделе Limitations: benchmark не решает вопрос полноты).
7. **Малый размер выборки.** 15 статей на корпус (2611.17052); «The rates reported here are therefore estimates for those two slices». Интервалы ±5–7 pp (Таблица 2) — широкие для сравнения систем с разницей в несколько пунктов.
8. **Конформизм в диалоге.** Дискуссия в 2612.05742 повышает корреляцию без роста точности; значит, раунды диалога нужно отдельно измерять (стоимость и вклад).
9. **Отрицательная выборка.** Для любого «комитет лучше» нужен и результат «нет различия», и мощность; PACE показывает, что при малом размере эффекта знак может быть любым.
10. **Версии моделей.** 2611.17052: «Exact reproduction of any system here requires the frozen commercial model versions, which will be deprecated.»

---

## До окна (контекст)

Не больше пяти работ. Все даты проверены по странице arXiv или по указанным в тексте датам.

1. **2611.23283 — «When Single Agent Is Enough: Rethinking Multi-Agent Systems for Automated Code Review»** (Li, Dam, Ahmed). Статус: **полный текст**. Дата: «Submitted on 24 Oct 2026» (abs-страница) и `v1 Sat, 24 Oct 2026`. **Вне окна по дате**, хотя ID начинается с 2611 — расхождение, объяснения в источнике нет. Что сказано: «SA approaches perform comparably to—and sometimes outperform—MA systems, despite their simpler design» (аннотация). Стоимость (раздел 4.3): «On average, C-ChatGPT used 1,610 tokens on RCG and 1,645 on CR for each data instance, while Hydra Reviewer had 47,222 on RCG and 47,627 on CR» и «SA-ReAct processed 3,667 tokens on RCG and 2,571 on CR, while MA-ReAct used 35,031 on RCG and 50,407 on CR». Эталон — CuRev (Java); метрики — LLM-судьи. https://arxiv.org/abs/2611.23283

2. **2604.02460 — Tran & Kiela, «Single-Agent LLMs Outperform Multi-Agent Systems on Multi-Hop Reasoning Under Equal Thinking Token Budgets»**. Статус: **аннотация** (читал аннотацию и разделы сравнения фрагментом). Дата: «Submitted on 2 Apr 2026». Что сказано: «SAS consistently match or outperform MAS on multi-hop reasoning under matched reasoning-token budgets» (аннотация). Ограничение: задача — многошаговое рассуждение, а не ревью. https://arxiv.org/abs/2604.02460

3. **2508.17536 — Choi, Zhu, Li, «Debate or Vote: Which Yields Better Decisions in Multi-Agent Large Language Models?»**. Статус: **аннотация**. Дата: «Submitted on 24 Aug 2025». Что сказано: «Majority Voting alone accounts for most of the performance gains typically attributed to MAD» (аннотация); «debate alone does not improve expected correctness» (аннотация). Семь NLP-задач. https://arxiv.org/abs/2508.17536

4. **2404.18796 — Verga et al., «Replacing Judges with Juries: Evaluating LLM Generations with a Panel of Diverse Models» (PoLL)**. Статус: **аннотация**. Дата: «Submitted on 29 Apr 2024». Что сказано: «a PoLL composed of a larger number of smaller models outperforms a single large judge, exhibits less intra-model bias due to its composition of diverse models» (аннотация). Задачи — QA и др., не ревью. https://arxiv.org/abs/2404.18796

5. **2305.14325 — Du et al., «Improving Factuality and Reasoning in Language Models through Multiagent Debate»**. Статус: **аннотация**. Дата: «Submitted on 23 May 2023». Что сказано: «multiple language model instances propose and debate their individual responses ... over multiple rounds» (аннотация). Это исходная работа по дебатам, на которую ссылаются все последующие. https://arxiv.org/abs/2305.14325

Вне окна и не взято в контекст (для полноты): 2605.29800 (Kohli, «Nine Judges, Two Effective Votes», дата май 2026, **сниппет**: «the best single judge matched or beat the full panel in every condition»); 2609.22512 (**сниппет**); 2608.25937 (дата август 2026, **сниппет**).

---

## Пробелы и блокеры

- **Нет прямого сравнения «комитет против одного при равной цене» на ревью-задаче в окне.** Это главный вывод поиска, и он важен для постановки: пустая клетка существует.
- **Таблица 7 в 2612.05742.** Колонки «LLMs 1 / 8» и «Humans 1 / 2 / 3» не расшифрованы однозначно в моём чтении; парентезы «(vs. 80%)» трактую по паттерну абзаца. Перед использованием — проверить по Таблице 7 и приложению.
- **Самопредпочтение судьи (2611.17052, Приложение E).** Тест есть, числа не извлечены.
- **G2 в 2612.05742** читан не до конца (обрыв «at equal panel size stronger models ...»).
- **Anthropic.** Сниппеты поиска («fewer subagents», Oct 2026 guide, Ofir Press пост) — вторичные, первоисточник не найден; статус «сниппет», в фактах не используются. Это отдельная задача автора (см. `anthropic.md` в той же папке).
- **Блог GitHub ReviewBench** недоступен (`blog.github.com`, ENOTFOUND). Для его цифр нужно разрешить домен в настройках сессии.
- **Вендорские данные Claude Code Review** («$15–25 per review», «84% of large PRs get findings», «41% disagreement among three sub-agents» у одного разработчика) — **сниппет** из поиска и вторичных постов; не проверено у первоисточника (claude.com/blog/code-review не открывал).
- **SPOT и «21.1% recall»** — сниппет, вне окна.
- **Ограничения мои:** полных текстов прочитано 5 (четыре из окна: 2611.17052, 2612.05742, 2611.17610, 2611.40719; один контекстный: 2611.23283); остальные работы — по аннотации или сниппету. Поисковых запросов WebSearch — 13, один WebFetch (blog.github.com) не выполнен из-за недоступного домена. Тексты отчитаны выборочно по ключевым разделам, а не целиком.
- **Связь с решением автора от 10.12.2026 («1 и 3 принимаю»):** пункт 3 — «совет против одного рецензента на истории Neu» — разморожен, ворота до PREREG. Эти заметки — вход для него; сам опыт здесь не ставится, площадка и бюджет — по слову автора.

---

## Предложения для постановки (мои, не утверждённые; требуют ворот CLAUDE.md)

1. Базы: (а) один рецензент; (б) один рецензент с K независимыми выборками при том же числе токенов (самосогласованность, frontier); (в) комитет. Сравнивать (в) с (б), а не с (а).
2. Эталон: ошибки, найденные позже в старых черновиках (реальные), плюс контрольные инъекции известного вида для оценки чувствительности; разбивка по согласию людей.
3. Наблюдаемые: frontier gap с парным бутстрепом по статьям; доля изменений после диалога «к истине / от истины»; корреляция ошибок в независимых первых ответах.
4. Контроль по силе моделей: ансамбль из одной сильной модели с персонами против разных моделей той же силы.
5. Заранее задать мощность и ожидаемый размер эффекта: в 2611.17052 интервалы ±5–7 pp на 15 статьях, поэтому пилоту нужно не меньше десятков статей (это моя оценка, по данным таблиц).

Вес опоры: по правилам проекта «по памяти» не используется; все опоры здесь — «полный текст» (2611.17052, 2612.05742, 2611.17610, 2611.40719, 2611.23283 вне окна) и «аннотация» (2604.02460, 2508.17536, 2404.18796, 2305.14325); сниппеты в выводах отмечены.
