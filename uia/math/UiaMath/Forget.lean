import Mathlib

/-!
# Сколько стоит точность и что даёт симметрия

Группа `G` действует на содержимом. Все точки одной орбиты для потребителя равноценны: например, нейроны слоя
можно переставить, и сеть ответит то же самое. Архив, которому разрешили вернуть любую точку орбиты, вправе
хранить самую удобную. Насколько он выиграет у архива, который обязан вернуть те же байты?

* `exact_price` — не больше чем на `⌈log₂|G|⌉` бит: точный архив берёт ту же удобную точку и дописывает, какой
  элемент группы к ней привёл;
* `orbit_needs` — но хотя бы для одной точки орбиты точность стоит не меньше `⌊log₂|орбиты|⌋` бит;
* `canon_iff` — склейка повторов с точностью до группы: одинаковы ровно те куски, у которых совпал канон;
* `size_doubleCoset` — чего пробовать не надо: кодек слеп к собственным симметриям;
* `merge_freedom` — вдвое крупнее упаковка — не больше одного бита на букву от свободы перестановок.
-/

namespace Uia

open Nat MulAction

section Bits

/-- Двоичная запись с единицей впереди: разным строкам — разные числа. -/
def num : List Bool → ℕ
  | [] => 1
  | b :: l => 2 * num l + b.toNat

theorem num_pos (l : List Bool) : 1 ≤ num l := by
  induction l with
  | nil => exact Nat.le_refl 1
  | cons b l ih => simp only [num]; omega

theorem num_injective : ∀ l m, num l = num m → l = m := by
  intro l
  induction l with
  | nil =>
      intro m h
      cases m with
      | nil => rfl
      | cons b m => have := num_pos m; simp only [num] at h; omega
  | cons a l ih =>
      intro m h
      cases m with
      | nil => have := num_pos l; simp only [num] at h; omega
      | cons b m =>
          simp only [num] at h
          have ha : a.toNat ≤ 1 := by cases a <;> decide
          have hb : b.toNat ≤ 1 := by cases b <;> decide
          have hab : a = b := by
            have : a.toNat = b.toNat := by omega
            cases a <;> cases b <;> first | rfl | exact absurd this (by decide)
          subst hab
          rw [ih m (by omega)]

theorem num_lt (l : List Bool) : num l < 2 ^ (l.length + 1) := by
  induction l with
  | nil => decide
  | cons b l ih =>
      have : b.toNat ≤ 1 := by cases b <;> decide
      simp only [num, List.length_cons, Nat.pow_succ] at ih ⊢
      omega

/-- Среди `2 ^ k` разных строк хотя бы одна не короче `k`. -/
theorem exists_long {X : Type*} (S : Finset X) (E : X → List Bool) (hE : Function.Injective E) {k : ℕ}
    (hk : 2 ^ k ≤ S.card) : ∃ x ∈ S, k ≤ (E x).length := by
  classical
  by_contra h
  push Not at h
  have hsub : S.image (fun x => num (E x)) ⊆ Finset.Ico 1 (2 ^ k) := by
    intro m hm
    obtain ⟨x, hx, rfl⟩ := Finset.mem_image.mp hm
    refine Finset.mem_Ico.mpr ⟨num_pos _, (num_lt _).trans_le (Nat.pow_le_pow_right (by norm_num) ?_)⟩
    exact h x hx
  have hc := Finset.card_le_card hsub
  have hi : (S.image fun x => num (E x)).card = S.card :=
    Finset.card_image_of_injective S fun x y h => hE (num_injective _ _ h)
  rw [hi, Nat.card_Ico] at hc
  have := Nat.one_le_two_pow (n := k)
  omega

end Bits

section Group

variable {G X : Type*} [Group G] [MulAction G X]

/-- **Точность стоит не больше `⌈log₂|G|⌉` бит.** Каким бы кодеком `E` ни сжимали, есть точный архив `A`, который
при любом `g` короче или длиннее сжатой точки `g • x` не больше чем на этот довесок. -/
theorem exact_price [Fintype G] (E : X → List Bool) (hE : Function.Injective E) :
    ∃ A : X → List Bool, Function.Injective A ∧
      ∀ x (g : G), (A x).length ≤ (E (g • x)).length + Nat.clog 2 (Fintype.card G) := by
  classical
  have hc : Fintype.card G ≤ Fintype.card (Fin (Nat.clog 2 (Fintype.card G)) → Bool) := by
    simpa using Nat.le_pow_clog one_lt_two (Fintype.card G)
  obtain ⟨tag⟩ := Function.Embedding.nonempty_of_card_le hc
  have hmin : ∀ x : X, ∃ g₀ : G, ∀ g : G, (E (g₀ • x)).length ≤ (E (g • x)).length :=
    fun x => Finite.exists_min fun g : G => (E (g • x)).length
  choose pick hp using hmin
  refine ⟨fun x => List.ofFn (tag (pick x)) ++ E (pick x • x), ?_, ?_⟩
  · intro x y h
    obtain ⟨h1, h2⟩ := List.append_inj h (by simp)
    have h3 : pick x = pick y := tag.injective (List.ofFn_injective h1)
    have h4 := hE h2
    rw [h3] at h4
    exact MulAction.injective _ h4
  · intro x g
    have := hp x g
    simp only [List.length_append, List.length_ofFn]
    omega

/-- **И не меньше `⌊log₂|орбиты|⌋`** хотя бы для одной точки: иначе орбиту не различить. -/
theorem orbit_needs (x : X) [Fintype (orbit G x)] (A : X → List Bool) (hA : Function.Injective A) :
    ∃ y ∈ orbit G x, Nat.log 2 (Fintype.card (orbit G x)) ≤ (A y).length := by
  classical
  haveI : Nonempty (orbit G x) := ⟨⟨x, mem_orbit_self x⟩⟩
  obtain ⟨y, hy, h⟩ := exists_long (orbit G x).toFinset A hA
    (k := Nat.log 2 (Fintype.card (orbit G x)))
    (by rw [Set.toFinset_card]; exact Nat.pow_log_le_self 2 Fintype.card_ne_zero)
  exact ⟨y, by simpa using hy, h⟩

/-- **Склейка с точностью до группы.** Канон — точка той же орбиты, одна на всю орбиту. Тогда сравнивать
достаточно каноны, и ни одного совпадения так не упустить. -/
theorem canon_iff (canon : X → X) (h1 : ∀ x, canon x ∈ orbit G x)
    (h2 : ∀ (g : G) x, canon (g • x) = canon x) (x y : X) : canon x = canon y ↔ orbit G x = orbit G y := by
  constructor
  · intro h
    rw [← orbit_eq_iff.mpr (h1 x), h, orbit_eq_iff.mpr (h1 y)]
  · intro h
    obtain ⟨g, rfl⟩ := orbit_eq_iff.mp h
    exact h2 g y

/-- **Чего не пробовать.** `K` — преобразования, к которым кодек равнодушен. Размер после преобразования
одинаков на всём двойном классе `K g Stab(x)`; пробовать стоит по одному представителю. -/
theorem size_doubleCoset (L : X → ℕ) (K : Subgroup G) (hK : ∀ k ∈ K, ∀ x, L (k • x) = L x) (x : X) (g h : G)
    (e : h ∈ DoubleCoset.doubleCoset g (K : Set G) (stabilizer G x)) : L (h • x) = L (g • x) := by
  obtain ⟨k, hk, s, hs, rfl⟩ := DoubleCoset.mem_doubleCoset.mp e
  rw [mul_smul, mul_smul, mem_stabilizer_iff.mp hs, hK k hk]

end Group

/-- Функция переехала из места `a` в место `a'`, а зовёт тех же: её относительные адреса `r` сдвинулись. Канон —
абсолютный адрес `a + r`. По нему две копии узнаются как одна. -/
theorem moved_iff {ι M : Type*} [AddCommGroup M] (a a' : M) (r r' : ι → M) :
    (∃ v, a' = a + v ∧ ∀ i, r' i = r i - v) ↔ ∀ i, a' + r' i = a + r i := by
  constructor
  · rintro ⟨v, rfl, h⟩ i
    rw [h i]; abel
  · intro h
    refine ⟨a' - a, by abel, fun i => ?_⟩
    have : r' i = a + r i - a' := by rw [← h i]; abel
    rw [this]; abel

/-- **Бит на букву.** Слили две упаковки по `b` букв в одну. Способов переставить стало больше не сильнее, чем в
`2 ^ (2 b)` раз: свобода перестановок прибавляет не больше одного бита на букву. -/
theorem merge_freedom (b : ℕ) : (b + b)! ≤ 2 ^ (b + b) * (b ! * b !) := by
  rw [← Nat.add_choose_mul_factorial_mul_factorial b b, mul_assoc]
  exact Nat.mul_le_mul_right _ (Nat.choose_le_two_pow _ _)

/-- То же для `m` пар упаковок сразу, то есть для всего хранилища из `n = m (b + b)` букв. -/
theorem merge_freedom_all (b m : ℕ) : ((b + b)!) ^ m ≤ 2 ^ (m * (b + b)) * (b ! * b !) ^ m := by
  calc ((b + b)!) ^ m ≤ (2 ^ (b + b) * (b ! * b !)) ^ m := Nat.pow_le_pow_left (merge_freedom b) m
    _ = 2 ^ (m * (b + b)) * (b ! * b !) ^ m := by rw [mul_pow, ← pow_mul, mul_comm m]

end Uia
