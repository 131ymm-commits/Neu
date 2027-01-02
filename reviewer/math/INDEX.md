# Короткий указатель математика

Две области по решению автора 02.01.2027: **теория групп** и **арифметическая тензорная геометрия**. Целиком они в память не грузятся. Здесь — что в них есть и под какой вопрос это открывать. Само утверждение открывается по имени:

- `python3 -B tools/math_index.py find слово слово` — поиск по именам и пояснениям (база — `names.tsv`, 16 422 имени; пояснения в базе английские);
- `python3 -B tools/math_index.py show ИМЯ` — утверждение из библиотеки на закреплённом коммите;
- `python3 -B tools/math_index.py check parallels.json` — имена есть, цитаты дословны.

**Откуда.** Mathlib — `leanprover-community/mathlib4`, коммит `d398ba78e05f` (02.01.2027). Открытая библиотека OpenAI — `openai/math`, коммит `a2bbc6fd79ca` (31.12.2026), папка `lean/OAI`. Обзор — Tokuhiro Eto, [arXiv 2612.39031](https://arxiv.org/abs/2612.39031), 23.12.2026. Рукописи — `preprints/` той же библиотеки OpenAI. Читал Claude 02.01.2027: определения, формулировки и часть доказательств обзора; главы 1–2 рукописей «Euclidean geometry in the asymptotic spectrum of tensors» и «Arithmetic tensor geometry».

**Статусы.** «Lean» — утверждение есть в библиотеке, имя названо. «Lean по словам автора» — так сказано в обзоре, сами мы не открывали. «Бумага» — доказано только в тексте. «Заявлено» — громкие следствия рукописей (расширенная гипотеза Римана, abc, Бёрч — Свиннертон-Дайер и другие): рукописи не рецензированы, на них не опираться. Сборку этих библиотек мы не повторяли.

---

## А. Теория групп (Mathlib/GroupTheory, 180 файлов; рядом RepresentationTheory)

Что открывать под какой вопрос:

| Вопрос | Теорема или определение (Lean) |
|---|---|
| Сколько случаев останется, если одинаковые по симметрии считать один раз | `MulAction.sum_card_fixedBy_eq_card_orbits_mul_card_group` (лемма Бёрнсайда), `MulAction.card_orbit_mul_card_stabilizer_eq_card_group` (орбита — стабилизатор), `MulAction.selfEquivSigmaOrbitsQuotientStabilizer` (формула классов) |
| Что обязано сохранять отображение, которое уважает симметрию | `MulActionHom.map_mem_fixedPoints`; определения — `GroupAction/Hom`, `GroupAction/Defs` (`orbit`, `fixedPoints`, `stabilizer`) |
| Сколько неподвижных точек обязано быть | `IsPGroup.card_modEq_card_fixedPoints` |
| Что остаётся после усреднения по группе; сколько есть независимых неизменных величин | `Representation.isProj_averageMap`, `FDRep.average_char_eq_finrank_invariants`, `Representation.char_orthonormal` |
| Какие проверки различают все элементы | `CommGroup.exists_apply_ne_one_of_hasEnoughRootsOfUnity` (характеры разделяют точки), `CommGroup.card_monoidHom_of_hasEnoughRootsOfUnity` |
| Чего судья не различает | отношения эквивалентности, согласованные с действием: `Con`, `Con.ker`, `Con.lift`; разбиения на блоки — `GroupAction/Blocks`, `MulAction.IsBlock…` |
| Можно ли покрыть всё несколькими смежными классами | `Subgroup.exists_finiteIndex_of_leftCoset_cover`, файл `CosetCover` (лемма Неймана) |
| Делимость и размер подгруппы | `Subgroup.card_subgroup_dvd_card`, `Subgroup.card_eq_card_quotient_mul_card_subgroup`, файл `Index` |
| Насколько группа переставляет всё, а не часть | `MulAction.IsMultiplyPretransitive`, `GroupAction/Primitive`, `GroupAction/Jordan` |
| Как устроена связь двух половин | `Goursat` (подгруппа произведения), `SemidirectProduct`, `RegularWreathProduct`, `DoubleCoset` |
| Насколько далеко от перестановочности | `commProb`, `commProb_pos`, `commProb_prod` |
| Строение конечных коммутативных групп; сравнение по остаткам | `FiniteAbelian/Basic`, `FiniteAbelian/Duality`, `QuotientGroup/ModEq` |

Все файлы раздела (имя — о чём):

- **(верхний уровень):** `Archimedean` — Archimedean groups; `ArchimedeanDensely` — Archimedean groups are either discrete or densely ordered; `ClassEquation`; `Commensurable` — Commensurability for subgroups; `CommutingProbability`; `Complement` — Complements; `CoprodI` — The coproduct (a.k.a. the free product) of groups or monoids; `CosetCover` — Lemma of B. H. Neumann on coverings of a group by cosets; `DedekindFinite` — Finite monoids are Dedekind-finite; `Descent` — Descent Theorem; `Divisible` — Divisible and rootable groups; `DivisibleHull` — Divisible Hull of an abelian group; `DoubleCoset` — Double cosets; `EckmannHilton` — Eckmann-Hilton argument; `Exponent` — Exponent of a group; `FiniteIndexNormalSubgroup` — Finite-index normal subgroups; `FinitelyPresentedGroup` — Finitely Presented Groups; `Finiteness` — Finitely generated monoids and groups; `FixedPointFree` — Fixed-point-free automorphisms; `Focal` — Focal Subgroup Theorem; `Frattini` — The Frattini subgroup; `FreeAbelianGroup` — Free abelian groups; `Generators` — Group generators as data; `Goursat` — Goursat's lemma for subgroups; `HNNExtension` — HNN Extensions of Groups; `Index` — Index of a Subgroup; `IndexNSmul` — Lemmas about index and multiplication-by-n; `IndexNormal` — Subgroups of small index are normal; `IsPerfect` — Perfect groups; `IsSubnormal` — Subnormal subgroups; `Nilpotent` — Nilpotent groups; `NoncommCoprod` — Canonical homomorphism from a pair of monoids; `NoncommPiCoprod` — Canonical homomorphism from a finite family of monoids; `OrderOfElement` — Order of an element; `PGroup` — p-groups; `Presentation` — Group presentations as data; `PresentedGroup` — Defining a group given by generators and relations; `PushoutI` — Pushouts of Monoids and Groups; `Rank` — Rank of a group; `RegularWreathProduct`; `ResiduallyFinite` — Residually Finite Groups; `Schreier` — Schreier's Lemma; `SchurZassenhaus` — The Schur-Zassenhaus Theorem; `SemidirectProduct`; `Solvable` — Solvable Groups; `Sylow` — Sylow theorems; `Torsion` — Torsion groups; `Transfer` — The Transfer Homomorphism.
- **Abelianization:** `Defs` — The abelianization of a group; `Finite` — The abelianization of a finite group is finite.
- **Commutator:** `Basic` — Commutators of Subgroups; `Finite` — Commutators of finite direct products.
- **Congruence:** `Basic` — Congruence relations; `BigOperators` — Interactions between `∑, ∏` and `(Add)Con`; `Defs` — Congruence relations; `Hom` — Congruence relations and homomorphisms; `Opposite` — Congruences on the opposite of a group; `Star` — Helpers for working with star operators on quotients.
- **Coprod:** `Basic` — Coproduct (free product) of two monoids or groups.
- **Coset:** `Basic` — Cosets; `Card` — Lagrange's theorem: the order of a subgroup divides the order of the group; `Defs` — Cosets.
- **Coxeter:** `Basic` — Coxeter groups and Coxeter systems; `Inversion` — Reflections, inversions, and inversion sequences; `Length` — The length function, reduced words, and descents; `Matrix` — Coxeter matrices.
- **FiniteAbelian:** `Basic` — Structure of finite(ly generated) abelian groups; `Duality` — Duality for finite abelian groups.
- **FreeGroup:** `Basic` — Free groups; `Center` — Center and centralizers of free groups; `CyclicallyReduced` — Cyclically reduced words in free groups; `GeneratorEquiv` — Isomorphisms between free groups imply equivalences of their generators; `IsFreeGroup` — Free groups structures on arbitrary types; `NielsenSchreier` — The Nielsen-Schreier theorem; `Orbit` — Orbits of `FreeGroup.startsWith`; `Reduce` — The maximal reduction of a word in a free group.
- **GroupAction:** `Basic` — Basic properties of group actions; `Blocks`; `CardCommute` — Properties of group actions involving quotient groups; `ConjAct` — Conjugation action of a group on itself; `Defs` — Definition of `orbit`, `fixedPoints` and `stabilizer`; `DomAct/ActionHom` — Action of `Mᵈᵐᵃ` on `α →[N] β` and `A →+[N] B`; `DomAct/Basic` — Type tags for right action on the domain of a function; `Embedding` — Group actions on embeddings; `FixedPoints` — Properties of `fixedPoints` and `fixedBy`; `FixingSubgroup` — Fixing submonoid, fixing subgroup of an action; `Hom` — Equivariant homomorphisms; `IndexedFamily/SymmetryGroup` — Symmetry groups; `IterateAct` — Monoid action by iterates of a map; `Iwasawa` — Iwasawa criterion for simplicity; `Jordan` — Theorems of Jordan; `MultiplePrimitivity` — Multiply preprimitive actions; `MultipleTransitivity`; `OfQuotient` — MulAction, DistribMulAction and MulDistribMulAction of quotient group on fixed points; `Period` — Period of a group action; `Pointwise` — Pointwise actions of equivariant maps; `Primitive` — Primitive actions; `Quotient` — Properties of group actions involving quotient groups; `Ring` — Commutativity and associativity of action of integers on rings; `SubMulAction` — Sets invariant to a `MulAction`; `SubMulAction/Closure` — Closure and finiteness of `SubMulAction` and `SubAddAction`; `SubMulAction/Combination` — Combinations; `SubMulAction/OfFixingSubgroup` — SubMulActions on complements of invariant subsets; `SubMulAction/OfStabilizer` — The SubMulAction of the stabilizer of a point on the complement of that point; `SubMulAction/Pointwise` — Pointwise monoid structures on SubMulAction; `Support` — Support of an element under an action; `Transitive` — Complements to pretransitive actions.
- **GroupExtension:** `Basic` — Basic lemmas about group extensions; `Defs` — Group Extensions.
- **MonoidLocalization:** `Away` — Localizing commutative monoids away from an element; `Basic` — Localizations of commutative monoids; `Cardinality` — Cardinality of localizations of commutative monoids; `DivPairs` — Submonoid of pairs with quotient in a submonoid; `Divisibility` — Divisibility in localizations of commutative monoids; `Finite` — Localization of a finitely generated submonoid; `GrothendieckGroup`; `Lemmas` — Lemmas about localizations of commutative monoids; `Maps` — Mapping properties of monoid localizations; `MonoidWithZero` — Localizations of commutative monoids with zeroes; `Order` — Ordered structures on localizations of commutative monoids; `UniqueFactorization` — Localization preserves unique factorization.
- **Nilpotent:** `LowerCentralSeries`.
- **Order:** `Min` — Minimum order of an element.
- **OreLocalization:** `Basic` — Localization over left Ore sets; `Cardinality` — Cardinality of Ore localizations; `OreSet` — (Left) Ore sets.
- **Perm:** `Basic` — Extra lemmas about permutations; `Centralizer` — Centralizer of a permutation and cardinality of conjugacy classes in the symmetric groups; `Closure` — Closure results for permutation groups; `ClosureSwap` — Subgroups generated by transpositions; `ConjAct` — Some lemmas pertaining to the action of `ConjAct (Perm α)` on `Perm α`; `Cycle/Basic` — Cycles of a permutation; `Cycle/Concrete` — Properties of cyclic permutations constructed from lists/cycles; `Cycle/Factors` — Cycle factors of a permutation; `Cycle/PossibleTypes` — Possible cycle types of permutations; `Cycle/Type` — Cycle Types; `DomMulAct` — Subgroup of `Equiv.Perm α` preserving a function; `Fin` — Permutations of `Fin n`; `Finite` — Permutations on `Fintype`s; `List` — Permutations from a list; `MaximalSubgroups` — Maximal subgroups of the symmetric groups; `Option` — Permutations of `Option α`; `Sign` — Sign of a permutation; `Subgroup` — Lemmas about subgroups within the permutations (self-equivalences) of a type `α`; `Support`; `Support/Basic` — Support of a permutation: basic results; `Support/Disjoint` — Disjoint permutations; `Support/Finset/Basic` — The support of a permutation as a `Finset`; `Support/Finset/Card` — Cardinality of the support of a permutation; `Support/NoncommProd` — Support of a non-commutative product of permutations; `ViaEmbedding` — `Equiv.Perm.viaEmbedding`, a noncomputable analogue of `Equiv.Perm.viaFintypeEmbedding`.
- **QuotientGroup:** `Basic` — Quotients of groups by normal subgroups; `Defs` — Quotients of groups by normal subgroups; `Finite` — Deducing finiteness of a group; `ModEq` — Congruence modulo multiples and congruence modulo `AddSubgroup.zmultiples _`; `Simple` — Simplicity of quotient groups; `UnitsModPow` — Units modulo `n`-th powers.
- **SpecificGroups:** `Alternating` — Alternating Groups; `Alternating/Centralizer` — Centralizer of an element in the alternating group; `Alternating/KleinFour` — The Klein Four subgroup of an alternating group on 4 letters; `Alternating/MaximalSubgroups` — Maximal subgroups of the alternating group; `Alternating/Simple` — The alternating group is simple; `Cyclic` — Further properties of cyclic groups; `Cyclic/Basic` — Cyclic groups; `Cyclic/Subgroup` — Subgroups of cyclic groups; `Dihedral` — Dihedral Groups; `KleinFour` — Klein Four Group; `Quaternion` — Quaternion Groups; `VirtuallyCyclic` — Virtually cyclic groups; `ZGroup` — Z-Groups.
- **Subgroup:** `Center` — Centers of subgroups; `Centralizer` — Centralizers of subgroups; `Saturated` — Saturated subgroups; `Simple` — Simple groups.
- **Submonoid:** `Center` — Centers of monoids; `Centralizer` — Centralizers of magmas and monoids; `Inverses` — Submonoid of inverses.
- **Subsemigroup:** `Center` — Centers of semigroups, as subsemigroups; `Centralizer` — Centralizers in semigroups, as subsemigroups; `Lemmas` — Lemmas about subsemigroups.

Группы в библиотеке OpenAI (`lean/OAI/GroupTheory`) — постройки отдельных работ: периодические, полициклические, гиперболические, простые аменабельные группы, задачи Буна — Хигмана, Томпсона, Артина. В базу имён взяты только теоремы с пояснением. Под наши вопросы сами по себе не подходят; открывать по поиску.

---

## Б. Арифметическая тензорная геометрия

**О чём она.** У тензора несколько ножек, каждая стоит в своей точке. Общая метка — это одно значение, которое знают сразу несколько точек. У общей метки есть цена. Цену нельзя сбить никакими преобразованиями, которые делаются в каждой точке отдельно. Оценка держится при двух ошибках сразу: маленькой по величине и кратной большой степени двойки.

### Б1. Законы цены F(T; y) — обзор, Definition 3.1 и 3.2

| Закон | Содержание | Статус |
|---|---|---|
| (mono) | местное линейное преобразование на каждой ножке цену не повышает: S ≤ T ⇒ F(S) ≤ F(T) | закон |
| (mul) | цены независимых тензоров складываются: F(S ⊗ T) = F(S) + F(T) | закон; от остальных не следует |
| (push) | перегруппировка ножек в одной точке цену не меняет | закон; от остальных не следует |
| (add) | F(S + T) ≤ max(F(S), F(T)) + цена одного общего бита | закон «плоской» цены; от остальных не следует (пример нарушения — `Cr`) |
| (const) | все ножки в одной точке — цена 0 | следует |
| нормировка | провод на один бит между p и q стоит ровно расстояние между ними | без неё подходит F ≡ 0 |

### Б2. Что из законов следует

| Утверждение | Где | Статус |
|---|---|---|
| **Средняя ширина.** Метка с q значениями, общая для точек S, стоит ровно w(S)·log q, где w(S) = √(2π)·E max⟨s, g⟩, g — гауссов вектор | обзор, Theorem 3.4; `OAI.LinearAlgebra.SpectralBooks.meanWidth` | Lean: закон для плоских цен в библиотеке OpenAI; для ослабленных законов — Lean по словам автора обзора |
| Треугольник: w = половина периметра (три отдельных провода стоят целый периметр) | `…SpectralBooks.meanWidth_triangle` | Lean |
| Точка внутри выпуклой оболочки ширины не добавляет | `…meanWidth_union_of_subset_convexHull` | Lean |
| Сдвиг всех точек вместе ширины не меняет | `…meanWidth_translate` | Lean |
| Ширина суммы Минковского — сумма ширин | `…meanWidth_add` | Lean |
| Близкие наборы имеют близкую ширину | `…abs_meanWidth_sub_le` | Lean |
| Добавка точки к большему набору стоит не дороже, чем к меньшему (убывающая отдача) | `…SpectralPlacementPrices.diminishingIncrements`, `…intersectingSubmodular_iff_diminishingIncrements` | Lean |
| В двух точках цена любого тензора — расстояние × log ранга матрицы | обзор, Theorem 3.13 | бумага; часть — Lean по словам автора |
| Ранг через разрез не растёт при местных преобразованиях, умножается на независимых | `…Crossing.cutMatrix_rank_le_of_restriction`, `…SiteTensor.cutMatrix_rank_product` | Lean |
| Провод по одну сторону разреза имеет ранг 1, через разрез — свою размерность | `…Crossing.Wire.cutSpectrum_raw` | Lean |
| Сумма L слагаемых стоит не больше самого дорогого + цена метки с L значениями | `…subadditiveSpectral_sum_le`, `…subadditiveSpectral_exists_logb_summand` | Lean |
| Закон (add) равносилен любой сумме с потерей, которая растёт медленнее степени | обзор, Proposition 3.7 | Lean по словам автора |
| **Двойственность Штрассена.** S получается из T в пределе больших степеней ⇔ все спектральные точки φ дают φ(S) ≤ φ(T) | обзор, Theorem 2.10; строгий случай — `…powerComparison_of_spectral_lt` | теорема Штрассена 1988; строгий случай — Lean |
| Две разные спектральные точки упорядочивают какую-то пару тензоров наоборот | `…exists_opposing_evaluations` | Lean |
| Множество спектральных точек компактно | `…isCompact_normalizedSpectrum` | Lean |
| Общая метка стоит не меньше любого расстояния между её точками | поле `dist_le_diagonal` структуры `…SpectralPlacementPrices` | Lean (в определении) |

### Б3. Арифметическая часть

| Утверждение | Где | Статус |
|---|---|---|
| Исходный факт: целое n ≠ 0, кратное m, не меньше m по модулю; для нескольких простых — половина формулы произведения: Σ b_p·log p ≤ log|n| | обзор, (1) и (5) | элементарно |
| Если целые матрицы X ≡ B (mod M), то минор X порядка k делится на M^{max(k − rk B, 0)}; отсюда M^{r−s} ≤ ‖X‖^r | обзор, Proposition 5.1 | Lean по словам автора |
| Сравнение по разным простым складывается в одно по произведению, если цена подчиняется (add) | обзор, Lemma 6.3 (шаг китайской теоремы об остатках) | Lean по словам автора |
| Две ошибки сразу — маленькая и кратная 2^q — цену общего бита не сбивают: Y^{⊗n} = Z + G + L ⇒ какое-то слагаемое Z стоит не меньше n·w(Y) − o(n) | рукопись «Arithmetic tensor geometry», Theorem 1.1, Corollary 1.2 | бумага; по словам библиотеки, общие оценки в Lean не покрыты |
| Оценка типа Лиувилля: если степени X сравнимы по большому модулю с тензорами цены ≤ ms, то цена X примерно не больше s | обзор, Definition 5.2 | свойство отдельной цены, из законов не следует |

### Б4. Чего там нет

- Вероятностей ответов, судей, отбора, обучения. Любой перенос на нашу работу — наша догадка, пока не проверен пример.
- Формулы цены для четырёх и больше точек общего положения: она неизвестна (обзор, Remark 3.14).
