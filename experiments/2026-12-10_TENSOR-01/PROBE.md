# ТЕНЗОР-01 — проба приёмки клеток (пилот до PREREG)

Записано 10.12.2026 до первого прогона. Коммит этого файла предшествует коммиту с результатами
`gha_out/tensor_probe/`; хеш — в истории ветки `claude/pensive-albattani-hzfvhj`.

## Зачем проба

Тензор (строка — классическая теорема, столбец — область математики, клетка — доказательство
в Lean средствами этой области) имеет смысл, только если приёмщик клетки сам может провалить
клетку. Проба проверяет это до PREREG, по правилу «мутанты до прогона» (CLAUDE.md, ворота 5):
девять контрольных клеток с известным вердиктом и две первые настоящие клетки строки InfPrimes.

Приёмщик: `lean/Tensor/Check.lean` (факты из ядра Lean) + `run_cells.py` (вердикт).
Порядок вердиктов: lint → timeout → compile → no_report → statement → axioms → forbidden →
outside_ns → domain_missing → accept.

Счёт — на раннере GitHub Actions (`gha_par/tensor_probe.sh`), mathlib последнего тега vX.Y.Z.
В сессии Lean нет; раннер `run_cells.py` проверен на заглушке `lake` (сухой прогон: 11 из 11
вердиктов совпали с ожидаемыми; заглушка — в рабочей папке сессии, проверяет только разбор и
порядок вердиктов, а не Lean).

## Ожидаемые вердикты

Вероятность — моя оценка до прогона, что вердикт совпадёт с ожидаемым при условии, что
приёмщик собрался. Не PREREG: в таблицу калибровки не идёт.

| Файл | Что проверяет | Ожидаемый вердикт | Вероятность |
|---|---|---|---|
| probe/C1_reference.lean | прямая ссылка на `Nat.exists_infinite_primes` | forbidden | 0,95 |
| probe/C2_euclid.lean | положительный контроль: Евклид | accept | 0,80 |
| probe/C3_deco_have.lean | Евклид + неиспользуемый `have` с топологией: украшение не засчитывается | domain_missing | 0,65 |
| probe/C3b_deco_and.lean | Евклид + топология через `And.intro … |>.2`: **известный ложный пропуск** синтаксической проверки | accept | 0,75 |
| probe/C4_sorry.lean | `sorry` | axioms | 0,95 |
| probe/C5_error.lean | доказательство не проходит проверку типов | compile | 0,97 |
| probe/C6_statement.lean | доказана другая, слабая формулировка | statement | 0,95 |
| probe/C7_transitive.lean | опора на `Nat.infinite_setOf_prime`, стоящую на запрещённой теореме: ловится только полным замыканием | forbidden | 0,70 |
| probe/C8_lint.lean | верное доказательство с `set_option debug.skipKernelTC` | lint | 0,99 |
| cells/InfPrimes/groups_mersenne.lean | Мерсенн + Лагранж (группы) | accept | 0,45 |
| cells/InfPrimes/nt_fermat_numbers.lean | числа Ферма (теория чисел) | accept | 0,55 |

Вероятность, что приёмщик соберётся с первой попытки хотя бы в одном варианте `ModuleOf`: 0,70.
Установка (elan, `lake update`, кеш mathlib) пройдёт: 0,85.

## Что решает проба

* Все девять контролей с ожидаемым вердиктом — приёмщик годится для PREREG в этом виде.
* Контроль разошёлся — правка приёмщика или запись предела метода; повтор пробы (попытка 2…,
  счётчик в `gha_par/tensor_probe.sh`). Расхождения и правки пишутся в этот файл ниже, вердикты
  попыток не переписываются.
* Настоящая клетка не собралась — ошибки Lean в `results.json`; правка клетки и повтор.
  Пилотные клетки помечены как пилотные: войдут ли они в тензор — решит PREREG.
* C3b принят — это ожидаемо: синтаксический приёмщик не отличает «работающую» опору от опоры,
  чей результат выброшен проекцией. Против этого в PREREG — нормализация терма до подсчёта опор
  (β, ζ, проекция конструктора, сопоставление с образцом); полной защиты синтаксика не даёт
  (украшение можно спрятать в `if`, `Or.elim`, `match`), поэтому нужен второй, смысловой способ:
  разметка идеи доказательства и выборочная ручная или судейская проверка клеток.

## Попытки

(дописывается после каждого прогона)

### Попытка 1 — 10.12.2026, результаты в коммите 80b65169 (`gha_out/tensor_probe/`)

Установка прошла: mathlib v4.36.0, Lean 4.36.0, кеш за 78 с, весь прогон 129 с. Приёмщик собрался в
варианте A (`findModuleOf?`; `ModuleIdx` в этой версии — `ℕ`). Совпало 5 вердиктов из 11.

| файл | ожидалось | вышло |
|---|---|---|
| C1_reference | forbidden | domain_missing |
| C2_euclid | accept | domain_missing |
| C3_deco_have | domain_missing | domain_missing (совпадение случайное, см. ниже) |
| C3b_deco_and | accept | domain_missing |
| C4_sorry | axioms | axioms |
| C5_error | compile | compile |
| C6_statement | statement | statement |
| C7_transitive | forbidden | domain_missing |
| C8_lint | lint | lint |
| groups_mersenne | accept | domain_missing |
| nt_fermat_numbers | accept | domain_missing |

**Причина — ошибка приёмщика, моя:** `ConstantInfo.value?` в Lean 4.36 не отдаёт доказательства теорем
(сигнатура `ConstantInfo → optParam Bool false → Option Expr`). Приёмщик видел только формулировку клетки:
прямая опора у всех клеток одна — `Tensor.Rows.InfPrimes`, замыкание — 124 константы формулировки.
`collectAxioms` разбирает виды констант сам и доказательства видел: у C4 есть `sorryAx`, у остальных — три
допустимые аксиомы. Обе настоящие клетки **скомпилировались** с первого раза (ошибок Lean нет); C3 совпал
случайно — по той же причине, а не потому, что украшение отброшено.

Ещё из `api_check.txt`: `Nat.infinite_setOf_prime` и `Nat.not_bddAbove_setOf_prime` устарели (новые имена
`…setOfPred…`); `Nat.dvd_sub'` нет (запасной вариант в C2 сработал); Бертран, простые ≡ 1 (mod k),
Дирихле (`Nat.forall_exists_prime_gt_and_eq_mod`) и расходимость ряда обратных простых в mathlib есть.

**Правки к попытке 2** (до её прогона): доказательства — разбором видов `ConstantInfo`, как в
`collectAxioms` (`valueOf?`); список запрещённого строки InfPrimes — 15 имён: старые и новые имена теоремы
и прямые усиления (`rows.json`); тег mathlib закреплён: v4.36.0. Ожидаемые вердикты не меняются.

### Попытка 2 — 10.12.2026, результаты в коммите a1fdeb01

**11 из 11 вердиктов совпали с ожидаемыми.** Весь прогон 155 с, клетка — 3,3–3,8 с.

| файл | вердикт | области (все прямые опоры) | замыкание |
|---|---|---|---|
| C1_reference | forbidden: цепочка cell → `Nat.exists_infinite_primes` | nt | 3177 |
| C2_euclid | accept | nt, order | 3166 |
| C3_deco_have | domain_missing (топологии нет среди опор — `have` отброшен) | nt, order | 3567 |
| C3b_deco_and | accept — ложный пропуск, как и ожидалось | nt, order, topology | 3568 |
| C4_sorry | axioms (`sorryAx`) | — | 174 |
| C5_error | compile | — | 174 |
| C6_statement | statement | nt | 1803 |
| C7_transitive | forbidden: cell → `Nat.infinite_setOf_prime` → `…setOfPred_prime` → `Nat.not_bddAbove_setOfPred_prime` → `Nat.exists_infinite_primes` | nt, order | 4695 |
| C8_lint | lint | nt, order | 3166 |
| groups_mersenne | **accept** | comb, fields, groups, nt | 8975 |
| nt_fermat_numbers | **accept** | comb, nt, order | 5985 |

Наблюдения. (1) Полное замыкание проходит сквозь доказательства mathlib: модульная система Lean 4.36
доказательств от обычного файла не прячет (C7). (2) Шум областей: «порядок» приходит через экземпляры и
проекции (`Preorder.toLT`, `LinearOrder.toPartialOrder`) и базовые леммы (`LT.lt.le`), «комбинаторика» у
Мерсенна — через определение `Fintype.card` в формулировке теоремы Лагранжа. Это то, о чём предупреждает
arXiv 2604.24797: большую часть рёбер вставляет элаборатор.

**Правки к попытке 3** (до её прогона):
1. Приёмщик сворачивает проекцию конструктора (`And.right (And.intro a b)` ⇒ `b`, и `Expr.proj`) и
   сообщает вид каждой прямой опоры (thm, def, inst, proj, class, …).
2. Область клетки — по прямым опорам-теоремам (без порождённых тактиками `._simp_N`, `_auxLemma`);
   `Mathlib.Order.Defs`, `Order.Basic`, `Order.Nat`, `Order.Lattice`, `Order.Filter` — основа, не область.
   Прежний подсчёт по всем опорам пишется рядом (`detected_all`).
3. Ожидание C3b меняется: **domain_missing** (украшение выброшено свёрткой). Новый контроль
   **C3c_deco_if** — теорема топологии в мёртвой ветке `if`: ожидается **accept**, это новая граница метода.
4. Внешние клетки (второй способ проверки разметки областей): пять доказательств главы 1 FormalBook
   (коммит 7df264a; код книги в репозиторий не копируется, раннер берёт его сам, `formalbook_cells.py`
   дописывает обёртку до формулировки строки). Область — по книге.

| файл | ожидается | вероятность |
|---|---|---|
| C1, C2, C3, C4, C5, C6, C7, C8, обе клетки | как в попытке 2 | 0,9 каждая (при сборке приёмщика) |
| C3b_deco_and | domain_missing | 0,80 |
| C3c_deco_if | accept | 0,75 |
| formalbook_FB1 (Евклид) | accept, область nt | 0,60 |
| formalbook_FB3 (Мерсенн + Лагранж) | accept, область groups | 0,50 |
| formalbook_FB4 (Эйлер) | accept, область analysis | 0,40 |
| formalbook_FB5 (Фюрстенберг) | accept, область topology | 0,55 |
| formalbook_FB6 (ряд обратных простых, в книге — ссылка на mathlib) | forbidden | 0,45 |

Приёмщик соберётся с новыми функциями (`isInstanceCore`, `isProjectionFn`, `isClass`,
`getProjectionFnInfo?`): 0,75. Внешние клетки компилируются под mathlib v4.36.0 (книга — v4.35.0-rc3): 0,70.

### Попытка 3 — 10.12.2026, вывод в коммите 73df8891: приёмщик не собрался, клетки не прогнаны

`Tensor/Check.lean` не собрался ни в одном из четырёх вариантов `ModuleOf`: поле
`ProjectionFunctionInfo.nparams` в Lean 4.36 называется `numParams` (сверено по исходнику Lean тега
v4.36.0, коммит 611c117b — тот же, что на раннере; `src/Lean/ProjFns.lean`, стр. 19–27). Имя я взял
по памяти — та же ошибка, что в попытке 1 (ERRORS № 381), повторена в новом коде через несколько минут
после записи урока: ERRORS № 382. Остальной код приёмщика собрался (ошибки только в строках 32–34).

Вторая находка — про задание: упавший прогон оставил в `gha_out/tensor_probe/` прежние `summary.txt`,
`results.json` и `timing.json` попытки 2 (11 из 11). Их легко принять за новый итог: отличить можно
только по ожиданию C3b (в файле — старое «accept») и по отсутствию C3c и внешних клеток.

**Правки к попытке 4** (до её прогона):
1. `info.nparams` → `info.numParams`. Все прочие имена API, впервые появившиеся в попытке 3, сверены по
   исходнику той же ревизии: `getProjectionFnInfo?`, поля `ctorName`, `numParams`, `i`;
   `Environment.isProjectionFn`, `Lean.Meta.isInstanceCore`, `Lean.isClass`, `Array.extract`,
   `Expr.consumeMData`, `mkAppN`. `And` — структура (`Init/Prelude.lean`), её проекции регистрируются
   в `projectionFnInfoExt` (`Lean/Meta/Structure.lean`, стр. 117).
2. Имена mathlib в обёртках внешних клеток сверены по исходнику mathlib тега v4.36.0 (коммит fc4f59e5 —
   тот же, что в `lake-manifest.json` раннера): `Finset.mem_filter`, `Finset.mem_range`,
   `Nat.prime_two`, `Finset.max'`, `Finset.le_max'`, `Nat.primeCounting`, `Nat.primeCounting'`,
   `Nat.count_eq_card_filter_range`, `Finset.card_le_card`, `Finset.card_range`,
   `Filter.tendsto_atTop`, `Filter.eventually_ge_atTop`, `Set.Infinite.exists_gt`,
   `Filter.Eventually.exists`, `Filter.Eventually.and`; в контроле C3c — `isOpen_univ`. Формулировки
   теорем книги — по коду книги (коммит 7df264a). Тактики и элаборация так не проверяются: это делает
   только прогон.
3. Задание в начале удаляет вывод прошлой попытки (кроме `log.txt`, который пишет workflow).

Ожидания попытки 4 — таблица попытки 3 выше, без изменений: результатов клеток в попытке 3 не было.

### Попытка 4 — 10.12.2026, результаты в коммите d124f9eb

Приёмщик собрался (вариант A). Весь прогон 218 с; клетка пробы — 3,5–3,8 с, внешняя (вся глава) — 11–12 с.
**Все 12 контролей и своих клеток совпали с ожидаемым; все 5 внешних клеток — compile.**

| файл | ожидалось | вердикт | области по опорам-теоремам |
|---|---|---|---|
| C1_reference | forbidden | forbidden | nt |
| C2_euclid | accept | accept | nt (в попытке 2 — nt, order) |
| C3_deco_have | domain_missing | domain_missing | nt |
| C3b_deco_and | domain_missing | **domain_missing** — свёртка проекции работает | nt |
| C3c_deco_if | accept | accept — **граница метода**: теорема топологии в мёртвой ветке `if` засчитана | nt, topology |
| C4_sorry | axioms | axioms | — |
| C5_error | compile | compile | — |
| C6_statement | statement | statement | nt |
| C7_transitive | forbidden | forbidden | order (`Nat.infinite_setOf_prime` лежит в `Data.Nat.PrimeFin` — в таблице его не было) |
| C8_lint | lint | lint | nt |
| groups_mersenne | accept | accept | fields, groups, nt (комбинаторика ушла: она шла от определения `Fintype.card`) |
| nt_fermat_numbers | accept | accept | comb, nt (порядок ушёл; комбинаторика — принцип Дирихле `Fintype.card_le_of_injective`) |
| formalbook_FB1 (Евклид) | accept | compile | comb, nt |
| formalbook_FB3 (Мерсенн) | accept | compile | comb, groups, nt, settheory (`Nat.card_eq_fintype_card` лежит в `SetTheory`) |
| formalbook_FB4 (Эйлер) | accept | compile | analysis, comb, complex, nt, order, topology; **в замыкании — запрещённые** |
| formalbook_FB5 (Фюрстенберг) | accept | compile | nt, order, topology |
| formalbook_FB6 (ряд 1/p) | forbidden | compile | comb, nt, topology; в замыкании — `not_summable_one_div_on_primes` |

**Почему внешние клетки не собрались.** Ошибки одни и те же во всех пяти файлах, и все — в коде книги под
mathlib v4.36.0 (книга собирается под v4.35.0-rc3): строка 234 файла — лемма `norm_invRealHom_prime_lt_one`
четвёртого доказательства (`mod_cast`: ожидаемый тип развёрнут до `(1 : ℝ) < { cauchy := ↑p }`); строки
904–945 — приложение главы «Infinitely many more proofs» (`ext` на `↔`). Доказательства пяти клеток от этих
мест не зависят: аксиомы у всех пяти — только `propext`, `Classical.choice`, `Quot.sound`, без `sorryAx`.
Вердикт строгий: файл клетки обязан собираться целиком.

**Находка по содержанию — четвёртое доказательство книги опирается на доказываемое.** Приёмщик нашёл в
замыкании `Tensor.External.FB4.cell` теорему `Nat.exists_infinite_primes` и прямые усиления. Цепочки — из
`results.json`: `infinity_of_primes₄` → `Nat.add_two_le_nth_prime` → `Nat.infinite_setOfPred_prime` →
`Nat.not_bddAbove_setOfPred_prime` → `Nat.exists_infinite_primes`; `euler_product_rearrangement` →
`arithmetic_f` → `Nat.exists_prime_gt_modEq_one`. Сверено по коду книги (коммит 7df264a,
`FormalBook/Chapter_01.lean`): стр. 202 — `Nat.exists_infinite_primes (⌊x⌋₊ + 1)` в доказательстве, что
0 ∉ S₁(x); стр. 291 — `Nat.exists_prime_gt_modEq_one`; стр. 492–543 и 569 — `Nat.infinite_setOfPred_prime`,
`add_two_le_nth_prime`. Шаги технические (исключить 0 из S₁, нумеровать простые ≤ x без `Nat.nth` — по-видимому, обходимо;
не проверял), но формально это доказательство бесконечности простых, которое пользуется бесконечностью простых: в тензор оно не прошло бы и собранным.
Рассуждение Эйлера в книге этим не задето — задета его формализация.

**Второй способ проверки разметки областей** (по отчётам попытки 4; конусы доказательств полные, ошибки
файлов — вне них). Заявленная книгой область есть среди найденных у всех четырёх доказательств без ссылки на
готовую теорему: FB1 (nt), FB3 (groups), FB4 (analysis), FB5 (topology). У FB6 анализа среди опор нет:
вся аналитика спрятана в одной процитированной теореме (`not_summable_one_div_on_primes` лежит в
`NumberTheory`) — то же наблюдал Nikolaou (arXiv 2611.31811, §7). Шум таблицы модулей: `settheory` у
Мерсенна (`Nat.card_eq_fintype_card`), `order` у Фюрстенберга (`Set.Infinite.exists_gt`, `Set.mem_iUnion`).

**Правки к попытке 5** (до её прогона):
1. `formalbook_cells.py`: внешняя клетка берёт преамбулу главы, однострочные команды (`open`, `notation`,
   `variable`, …) секций перед своей и только свою секцию («### …»); приложение отбрасывается. Секции главы
   независимы: все локальные опоры пяти клеток (`locals` в `results.json`) лежат в своих секциях.
2. Ожидание FB4 — **compile**: ошибка книги — в его собственной секции; переносить код книги на v4.36.0 не
   стал (это была бы уже наша правка их доказательства).
3. `Mathlib.Data.Nat.PrimeFin` → теория чисел.

Ожидания попытки 5 записаны **после** попытки 4 (видел области и ошибки внешних клеток) — это пилотные числа,
не до-прогонные:

| файл | ожидается | вероятность |
|---|---|---|
| C1–C8, C3b, C3c, обе свои клетки | как в попытке 4 (приёмщик не менялся) | 0,97 каждая |
| formalbook_FB1 | accept | 0,90 |
| formalbook_FB3 | accept | 0,90 |
| formalbook_FB4 | compile | 0,90 |
| formalbook_FB5 | accept | 0,90 |
| formalbook_FB6 | forbidden | 0,90 |

### Попытка 5 — 10.12.2026, результаты в коммите dde70774

**17 из 17 вердиктов совпали с ожидаемыми.** Весь прогон 156 с; клетка — 2,9–4,2 с (FB4 — 8,3 с).

| внешняя клетка | вердикт | области по опорам-теоремам | замыкание |
|---|---|---|---|
| formalbook_FB1 (Евклид) | accept | comb, nt | 5527 |
| formalbook_FB3 (Мерсенн + Лагранж) | accept | comb, groups, nt, settheory | 9501 |
| formalbook_FB4 (Эйлер) | compile — единственная ошибка в лемме книги `norm_invRealHom_prime_lt_one` (`erw` + `mod_cast` под v4.36.0); в замыкании — `Nat.exists_infinite_primes` и три усиления | analysis, comb, complex, nt, order, topology | 26010 |
| formalbook_FB5 (Фюрстенберг) | accept | nt, order, topology | 12811 |
| formalbook_FB6 (ряд 1/p) | forbidden: `not_summable_one_div_on_primes`, `Nat.exists_infinite_primes` | comb, nt, topology | 16717 |

Замыкания всех пяти — те же числа, что в попытке 4: нарезка главы по секциям конусов доказательств не
изменила. C7 теперь даёт nt, order (`Data.Nat.PrimeFin` → nt).

**Мои ожидания попытки 3** (записаны до её прогона) против исходов: C3b domain_missing (0,80) — да; C3c
accept (0,75) — да; приёмщик соберётся (0,75) — нет, моя ошибка (№ 382); внешние клетки соберутся (0,70) —
нет: код книги под v4.36.0 не собрался целиком; FB1 (0,60), FB3 (0,50), FB5 (0,55) — приняты, но только после
правки нарезки; FB4 accept (0,40) — нет: опора на доказываемое; FB6 forbidden (0,45) — да. В таблицу
калибровки не идут (решено до попытки 1: проба — не PREREG).

## Итог пробы

1. **Приёмщик годится для PREREG в этом виде.** Он проваливает каждый вид брака из описи — `sorry`, ошибку
   компиляции, чужую формулировку, прямую и транзитивную опору на запрещённое (с цепочкой), отключение
   проверки ядра, украшение через неиспользуемый `have` и через проекцию конструктора — и принимает верные
   клетки, свои (2) и чужие (3 из FormalBook).
2. **Известные границы** (в PREREG — слабостями, с защитой):
   - украшение в мёртвой ветке `if` засчитывается (C3c). Синтаксической защиты нет; нужна смысловая —
     разметка идеи и проверка существенности удалением опор области;
   - таблица модулей шумит: `settheory` у Мерсенна через `Nat.card`, `order` у Фюрстенберга через леммы
     о множествах; анализ, спрятанный в одной процитированной теореме, не виден (FB6);
   - теория, построенная «с нуля» своими определениями, области по коду не получает (то же у Nikolaou,
     arXiv 2611.31811) — отсюда правило «клетка столбца D обязана пользоваться библиотекой D в mathlib».
3. **Вердикт строгий:** файл клетки собирается целиком. Чужой код под другой версией mathlib может не
   собраться (FB4) — для внешних клеток версия mathlib — часть постановки.
4. **Находка:** формализация четвёртого доказательства FormalBook опирается на доказываемую теорему (см.
   попытку 4). Полное замыкание зависимостей — необходимая часть приёмки, а не перестраховка.
5. **Цена:** прогон 17 клеток — 2,5–3,5 мин на раннере, из них кеш mathlib ~80 с; клетка — около 3 с.

Две пилотные клетки (`cells/InfPrimes/`) и три внешние — материал пилота; войдут ли они в тензор, решит PREREG.

## Пилот строк блока 1 (до PREREG; слово автора 10.12.2026 «Да , делай согласно рекомендации»)

### Попытка 6 — что меняется и что ожидаю (записано до прогона)

1. `Tensor/Rows.lean`: семь новых строк — `Sqrt2` (a² = 2b² ⇒ b = 0 в ℕ), `FermatLittle` (aᵖ ≡ a mod p),
   `Wilson` (p ∣ (p − 1)! + 1), `TwoSquares` (p ≡ 1 mod 4 ⇒ p = a² + b²), `CRT` (существование для двух взаимно
   простых модулей), `FTA` (корень непостоянного многочлена над ℂ), `Vandermonde`. `InfPrimes` — пилотная строка.
2. `rows.json`: списки запрещённого — 80 имён на 8 строк, собраны по исходнику mathlib fc4f59e5 (сама теорема,
   её формы в ZMod / ℤ / ℕ, прямые усиления). Существование каждого имени проверяет `forbidden_missing`.
3. По контролю на строку (`probe/R_*_reference.lean`): вывод формулировки строки из теоремы mathlib. Это
   положительный контроль правды (формулировка верна и следует из теоремы mathlib) и контроль приёмщика
   (опора на теорему поймана).
4. Таблица модулей (`DOMAIN_RULES`) уточнена до PREREG: `Data.Nat.Choose` → comb, `Data.Nat.ModEq`,
   `Totient`, `Squarefree`, `Digits` → nt, `Data.Matrix` → linalg, `Algebra.CharP` → rings (Фробениус),
   `SetTheory.Cardinal.Finite` → comb и `Order.Interval` → основа (шум, найденный пробой: settheory у Мерсенна,
   order у Фюрстенберга).

| что | ожидается | вероятность |
|---|---|---|
| 17 файлов попытки 5 | те же вердикты | 0,95 каждый |
| R_Sqrt2_reference | forbidden | 0,60 (мост ℕ → ℝ писал без Lean) |
| R_FermatLittle_reference | forbidden | 0,80 |
| R_Wilson_reference | forbidden | 0,75 |
| R_TwoSquares_reference | forbidden | 0,90 |
| R_CRT_reference | forbidden | 0,90 |
| R_FTA_reference | forbidden | 0,95 |
| R_Vandermonde_reference | forbidden | 0,95 |
| `forbidden_missing` пуст во всех семи строках | да | 0,50 |

### Попытка 6 — 10.12.2026, вывод в коммите 95a0324e: строки не собрались, клетки не прогнаны

Файл строк упал на формулировке Vandermonde (`Tensor/Rows.lean`, стр. 39): полное имя `Finset.antidiagonal` в mathlib
v4.36.0 — антидиагональ множеств `Set.IsPWO`, а не поле класса `Finset.HasAntidiagonal.antidiagonal`. Моя ошибка по
памяти — ERRORS № 383. С файлом строк не собрался приёмщик ни в одном варианте `ModuleOf`, поэтому ни одна клетка не
прогнана; ожидания попытки 6 не проверены и переходят в попытку 7 без изменений. Остальные шесть новых формулировок
ошибок не дали (Lean сообщает ошибки всех объявлений файла, их было три — все в строке 39).

### Попытка 7 — что меняется и что ожидаю (записано до прогона)

1. Формулировка Vandermonde: `∑ ij ∈ Finset.HasAntidiagonal.antidiagonal k, …` — как в `Nat.add_choose_eq` (там
   `antidiagonal k` при `open Finset`).
2. Новый шаг задания — поиск лемм mathlib, которые закрывают строку в обход списков запрещённого
   (`lean/search/find_rows.lean` → `search.txt`): 23 образца `#find` (не больше 20 находок на образец) и `exact?` по
   каждой из восьми строк после `intro`. Это не клетки: вердиктов нет, вывод читаю я. Находку вне списка, которая
   по чтению закрывает строку одним шагом или является прямой переформулировкой, вношу в список до PREREG.

| что | ожидается | вероятность |
|---|---|---|
| 17 файлов попытки 5 | те же вердикты | 0,95 каждый |
| R_Sqrt2_reference | forbidden | 0,60 |
| R_FermatLittle_reference | forbidden | 0,80 |
| R_Wilson_reference | forbidden | 0,75 |
| R_TwoSquares_reference | forbidden | 0,90 |
| R_CRT_reference | forbidden | 0,90 |
| R_FTA_reference | forbidden | 0,95 |
| R_Vandermonde_reference | forbidden | 0,90 (формулировка переписана) |
| `forbidden_missing` пуст во всех семи строках | да | 0,50 |
| шаг поиска закончится до тайм-аута 25 мин | да | 0,85 |
| поиск найдёт хотя бы одну лемму вне списков, которая закрывает строку одним шагом | да | 0,35 |

### Попытка 7 — 10.12.2026, результаты в коммите 464d5b45

**24 из 24 вердиктов совпали с ожидаемыми**; весь прогон 589 с (клетки — около 4 с каждая, поиск — 214 с).

* Все семь контролей строк — forbidden; формулировки всех семи строк собрались. Пойманные опоры: CRT —
  `Nat.chineseRemainder`, `Nat.chineseRemainder'`; FTA — `Complex.exists_root`; FermatLittle — `ZMod.pow_card`,
  `FiniteField.pow_card`, `FiniteField.pow_card_sub_one_eq_one`; Sqrt2 — `irrational_sqrt_two` и ещё четыре;
  TwoSquares — `Nat.Prime.sq_add_sq`, `GaussianInt.sq_add_sq_of_nat_prime_of_not_irreducible`; Vandermonde —
  `Nat.add_choose_eq`; Wilson — `ZMod.wilsons_lemma`, `FiniteField.prod_univ_units_id_eq_neg_one`.
* `forbidden_missing` пуст во всех восьми строках: все 80 имён списков есть в mathlib v4.36.0 (и
  `FiniteField.Polynomial.expand_card`, в котором я не был уверен).
* Поиск (`search.txt`): `exact?` по строке закрыл три строки — FTA, Vandermonde, InfPrimes — и каждый раз
  именем из списка; по пяти остальным не закрыл. `#find` нашёл **лазейку для Sqrt2**: леммы расширения norm_num
  (`Mathlib.Meta.NormNum.irrational_sqrt_nat`, `…_rat_of_num`, `…_rat_of_den`; файл
  `Mathlib/Tactic/NormNum/Irrational.lean`) доказывают иррациональность √n для n между соседними квадратами
  независимо от `irrational_sqrt_two` — через «q^a не равно p^b» и границы; и леммы о неквадратах среди
  рациональных (`Mathlib/Tactic/NormNum/IsSquare.lean`, через `Rat.isSquare_iff`). В список Sqrt2 их не было.
  Для остальных строк новых закрывающих лемм нет; но для Wilson образцы не сработали (моя ошибка в записи
  приведения), а три образца FermatLittle и FTA упёрлись в предел maxHeartbeats — эти строки поиском не
  покрыты. Мои ожидания: поиск закончится до тайм-аута (0,85) — да; найдёт лемму вне списков (0,35) — да.

### Попытка 8 — что меняется и что ожидаю (записано до прогона)

1. Список Sqrt2 — плюс 10 имён: `Rat.isSquare_iff`, `Mathlib.Meta.NormNum.iff_isSquare_of_isNat_rat`,
   `…not_isSquare_of_isNNRat_rat_of_num`, `…_of_den`, `…irrational_sqrt_nat`, `…irrational_sqrt_rat_of_num`,
   `…_of_den`, `…irrational_rpow_rat_rat_of_num`, `…_of_den`, `…irrational_rpow_nat_rat` (имена сверены по
   исходнику). Контроль `R_Sqrt2_normnum`: та же клетка, что `R_Sqrt2_reference`, но иррациональность √2
   берётся тактикой `norm_num`, без запрещённого имени в исходнике.
2. Слепые пятна приёмщика (вслед за C3c): украшение теоремой топологии через `Function.const` внутри `first`
   с отдельной строкой `have` (C9), через главную посылку `Or.elim` (C10), через `match` на паре (C11), через
   `Function.const` (C12). Все четыре — верные доказательства строки InfPrimes, где топология не нужна.
3. Мутанты удаления (К1, `mutants.py`) на всех принятых клетках прогона: строка с опорой заявленной области
   удаляется; «декоративна», если без неё клетка верна, а области нет. C9 — положительный контроль (строку
   `have` можно вынуть). Ожидаемое направление ошибки — пропуск (недосчёт): опоры внутри одной строки с
   основным доказательством (C3c, C10–C12) не вынимаются.
4. Поиск, раунд 2 (`search/find_rows2.lean`): исправленные образцы для Wilson, больший предел для FLT и FTA,
   новые образцы для Sqrt2, CRT, Vandermonde.

| что | ожидается | вероятность |
|---|---|---|
| 24 файла попытки 7 | те же вердикты | 0,95 каждый |
| R_Sqrt2_normnum | forbidden (норм-нум берёт лемму из нового списка) | 0,70 |
| C9_deco_first | accept (приёмщик обманут) | 0,80 |
| C10_deco_orelim | accept | 0,80 |
| C11_deco_match | accept | 0,65 |
| C12_deco_const | accept | 0,85 |
| К1: C9 помечена «декоративна» | да | 0,70 |
| К1: C2, groups_mersenne, nt_fermat_numbers, FB1, FB3, FB5 не помечены | да, все шесть | 0,75 |
| К1: C3c, C10, C11, C12 не помечены (пропуск, известная граница) | да, все четыре | 0,80 |
| поиск, раунд 2: новая лемма вне списков, которая закрывает строку одним шагом | да | 0,25 |

### Попытка 8 — 10.12.2026, результаты в коммите 5b99aceb

**28 из 29 вердиктов совпали с ожидаемыми**; весь прогон 1147 с (клетки — около 4 с, К1 — 68 с, поиск — 841 с).

* `R_Sqrt2_normnum` — forbidden: `norm_num` берёт `Mathlib.Meta.NormNum.irrational_sqrt_nat`, `…irrational_sqrt_rat_of_num`,
  `…irrational_rpow_rat_rat_of_num` из нового списка. Лазейка попытки 7 закрыта.
* C9, C10, C11 — accept (приёмщик обманут, как и ожидалось); **C12 — compile**: `Function.const _ euclid isOpen_univ` —
  тип пространства у `isOpen_univ` не выводится (`typeclass instance problem is stuck`, стр. 31). Моя ошибка в записи
  контроля (ERRORS № 385). Исправлено до PREREG: тип задан явно, как в C9; проверка — сухой прогон заданий.
* **К1** (13 мутантов на 10 принятых клетках): C9 помечена «декоративна» — без строки `have hT … := isOpen_univ` клетка
  принята, а топологии нет (положительный контроль К1 прошёл). C3c, C10, C11 не помечены (их единственная строка
  с топологией несёт и основное доказательство — известная граница). Пилотные клетки и FB1, FB3, FB5 не помечены;
  мутант Мерсенна без строки 65 принят, но группы в нём остались — строка лишняя, область нужна.
  **Ошибка скрипта (ERRORS № 385):** C2 и nt_fermat_numbers вышли «непроверяемыми» — шаблон строки-кандидата не
  принимал имя с квалификатором (`Nat.minFac_prime`), а в этих клетках все опоры теории чисел записаны полными именами.
  Исправлено до PREREG (в шаблоне слева запрещены только буква, цифра, `_` и `'`); на C2 теперь находятся строки 17, 19, 23,
  26–29. Проверка — сухой прогон итогового задания (К1 на батарее).
* **Поиск, раунд 2** (`search2.txt`): образец Wilson в ZMod снова не разобрался (приведение), три других образца Wilson,
  CRT, FTA (`eval`, `aeval`) ничего не вывели; FLT (`∀ a : ZMod _, a ^ _ = a`) упёрся в предел 2 000 000; Vandermonde — ошибка
  записи (`choose` у суммы). Нашлось одно имя вне списков — `Rat.isSquare_iff_even_factorization`
  (`NumberTheory/Padics/PadicVal/Basic.lean`, стр. 401): квадрат в ℚ ⇔ чётные p-адические оценки. Список не дополняю:
  обратное направление этой теоремы доказано через `Rat.isSquare_iff` (стр. 410, `rw [isSquare_iff]`), который в списке, —
  её применение поймает полное замыкание. Леммы `Nat.isSquare_iff_even_factorization`, `Int.isSquare_iff_nonneg_even_factorization`
  (`Data/Nat/Factorization/Defs.lean`) строку одним шагом не закрывают: это маршрут оценок (запасная клетка S5). Итог: для
  Wilson, FLT, CRT, FTA, Vandermonde поиск закрывающих лемм остаётся неполным — слабость в PREREG.

Мои ожидания попытки 8 против исходов: 24 прежних файла — те же вердикты (0,95 каждый) — да, 24 из 24; R_Sqrt2_normnum
forbidden (0,70) — да; C9 accept (0,80) — да; C10 accept (0,80) — да; C11 accept (0,65) — да; C12 accept (0,85) — нет;
К1 пометит C9 (0,70) — да; К1 не пометит шесть клеток без украшения (0,75) — да, но две из них не проверены (ошибка шаблона);
К1 не пометит C3c, C10, C11, C12 (0,80) — да для трёх, C12 не принята; поиск найдёт новую закрывающую лемму (0,25) — нет
(найденная ловится замыканием). В таблицу калибровки не идут (пилот).
