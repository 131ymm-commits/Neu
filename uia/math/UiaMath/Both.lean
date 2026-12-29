import Mathlib

/-!
# Двум читателям сразу не угодить

Одно и то же содержимое читают двумя способами: одному нужны строки, другому столбцы; или одни страницы при
одном запуске, другие при другом. Раскладка одна. Пусть страница первого читателя поднимает не больше `r`
упаковок, страница второго — не больше `s`. Тогда `r` и `s` не могут быть малы оба: их произведение ограничено
снизу числом букв и размером упаковки. Уменьшил одно — выросло другое, как в соотношении неопределённостей.

* `two_readers` — сама граница;
* `tiles_reach` — она достигается: квадратные плитки дают равенство.

Отсюда правило: если горячи оба способа, выбирают плитку или хранят две копии; третьего не дано.
-/

namespace Uia

open Finset

variable {P I J K : Type*} [Fintype P] [Fintype I] [Fintype J] [Fintype K]
  [DecidableEq I] [DecidableEq J] [DecidableEq K]

/-- Пары «страница, упаковка», у которых есть общая буква, посчитаны двумя способами. -/
theorem pairs_twice (c : P → I) (d : P → J) :
    ∑ j, ((univ.filter fun p => d p = j).image c).card = ∑ i, ((univ.filter fun p => c p = i).image d).card := by
  classical
  have h := Finset.sum_card_bipartiteAbove_eq_sum_card_bipartiteBelow
    (s := (univ : Finset J)) (t := (univ : Finset I)) (fun j i => ∃ p, d p = j ∧ c p = i)
  have h1 : ∀ j, (univ : Finset I).bipartiteAbove (fun j i => ∃ p, d p = j ∧ c p = i) j =
      (univ.filter fun p => d p = j).image c := fun j => by
    ext i; simp [Finset.mem_bipartiteAbove]
  have h2 : ∀ i, (univ : Finset J).bipartiteBelow (fun j i => ∃ p, d p = j ∧ c p = i) i =
      (univ.filter fun p => c p = i).image d := fun i => by
    ext j; simp [Finset.mem_bipartiteBelow, and_comm]
  simpa only [h1, h2] using h

/-- **Двум читателям сразу не угодить.** `c` — страницы первого, `e` — второго, буква определяется парой своих
страниц; `d` — упаковки, в каждой не больше `b` букв. -/
theorem two_readers (c : P → I) (e : P → K) (d : P → J) (inj : Function.Injective fun p => (c p, e p)) {b r s : ℕ}
    (hb : ∀ j, (univ.filter fun p => d p = j).card ≤ b)
    (hr : ∀ i, ((univ.filter fun p => c p = i).image d).card ≤ r)
    (hs : ∀ k, ((univ.filter fun p => e p = k).image d).card ≤ s) :
    Fintype.card P ^ 2 ≤ b * (r * Fintype.card I) * (s * Fintype.card K) := by
  let n : J → ℕ := fun j => (univ.filter fun p => d p = j).card
  let R : J → ℕ := fun j => ((univ.filter fun p => d p = j).image c).card
  let S : J → ℕ := fun j => ((univ.filter fun p => d p = j).image e).card
  -- упаковка умещается в свой прямоугольник «строки × столбцы»
  have box : ∀ j, n j ≤ R j * S j := fun j => by
    have := Finset.card_le_card_of_injOn (s := univ.filter fun p => d p = j)
      (t := (univ.filter fun p => d p = j).image c ×ˢ (univ.filter fun p => d p = j).image e) (fun p => (c p, e p))
      (fun p hp => Finset.mem_product.mpr ⟨Finset.mem_image_of_mem c hp, Finset.mem_image_of_mem e hp⟩) inj.injOn
    simpa [Finset.card_product] using this
  have all : Fintype.card P = ∑ j, n j := by
    simpa using Finset.card_eq_sum_card_fiberwise (f := d) (s := univ) (t := univ) (fun p _ => Finset.mem_univ _)
  have hR : ∑ j, b * R j ≤ b * (r * Fintype.card I) := by
    rw [← Finset.mul_sum]
    refine Nat.mul_le_mul_left b ?_
    calc ∑ j, R j = ∑ i, ((univ.filter fun p => c p = i).image d).card := pairs_twice c d
      _ ≤ ∑ _i : I, r := Finset.sum_le_sum fun i _ => hr i
      _ = r * Fintype.card I := by simp [mul_comm]
  have hS : ∑ j, S j ≤ s * Fintype.card K := by
    calc ∑ j, S j = ∑ k, ((univ.filter fun p => e p = k).image d).card := pairs_twice e d
      _ ≤ ∑ _k : K, s := Finset.sum_le_sum fun k _ => hs k
      _ = s * Fintype.card K := by simp [mul_comm]
  rw [all]
  calc (∑ j, n j) ^ 2 ≤ (∑ j, b * R j) * ∑ j, S j :=
        Finset.sum_sq_le_sum_mul_sum_of_sq_le_mul _ (fun _ _ => Nat.zero_le _) (fun _ _ => Nat.zero_le _) fun j _ => by
          calc n j ^ 2 = n j * n j := sq _
            _ ≤ b * (R j * S j) := Nat.mul_le_mul (hb j) (box j)
            _ = b * R j * S j := (mul_assoc _ _ _).symm
    _ ≤ b * (r * Fintype.card I) * (s * Fintype.card K) := Nat.mul_le_mul hR hS

/-- Чисел `x` с данным `x / a` не больше `a`. -/
theorem div_fiber (m a y : ℕ) (ha : 0 < a) : (univ.filter fun x : Fin m => (x : ℕ) / a = y).card ≤ a := by
  have h : ((univ.filter fun x : Fin m => (x : ℕ) / a = y).image Fin.val) ⊆ Finset.Ico (y * a) (y * a + a) := by
    intro z hz
    simp only [Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and] at hz
    obtain ⟨x, hx, rfl⟩ := hz
    have h1 := Nat.div_add_mod (x : ℕ) a
    have h2 := Nat.mod_lt (x : ℕ) ha
    rw [hx, mul_comm] at h1
    exact Finset.mem_Ico.mpr ⟨by omega, by omega⟩
  have := Finset.card_le_card h
  rwa [Finset.card_image_of_injective _ Fin.val_injective, Nat.card_Ico, Nat.add_sub_cancel_left] at this

/-- **Граница достигается.** Таблица `(t a) × (t a)`, плитки `a × a`: и строка, и столбец поднимают `t` плиток, в плитке
`a * a` букв, а в неравенстве выше стоит равенство. -/
theorem tiles_reach (t a : ℕ) (ha : 0 < a) :
    let d : Fin (t * a) × Fin (t * a) → ℕ × ℕ := fun p => ((p.1 : ℕ) / a, (p.2 : ℕ) / a)
    (∀ y, (univ.filter fun p => d p = y).card ≤ a * a) ∧
    (∀ i, ((univ.filter fun p : Fin (t * a) × Fin (t * a) => p.1 = i).image d).card ≤ t) ∧
    (∀ k, ((univ.filter fun p : Fin (t * a) × Fin (t * a) => p.2 = k).image d).card ≤ t) ∧
    Fintype.card (Fin (t * a) × Fin (t * a)) ^ 2 =
      a * a * (t * Fintype.card (Fin (t * a))) * (t * Fintype.card (Fin (t * a))) := by
  intro d
  have small : ∀ x : Fin (t * a), (x : ℕ) / a < t := fun x => (Nat.div_lt_iff_lt_mul ha).mpr x.2
  refine ⟨fun y => ?_, fun i => ?_, fun k => ?_, ?_⟩
  · have : (univ.filter fun p => d p = y) ⊆
        (univ.filter fun x : Fin (t * a) => (x : ℕ) / a = y.1) ×ˢ (univ.filter fun x : Fin (t * a) => (x : ℕ) / a = y.2) := by
      intro p hp
      have hp := (Finset.mem_filter.mp hp).2
      exact Finset.mem_product.mpr ⟨Finset.mem_filter.mpr ⟨Finset.mem_univ _, congrArg Prod.fst hp⟩,
        Finset.mem_filter.mpr ⟨Finset.mem_univ _, congrArg Prod.snd hp⟩⟩
    refine (Finset.card_le_card this).trans ?_
    rw [Finset.card_product]
    exact Nat.mul_le_mul (div_fiber _ _ _ ha) (div_fiber _ _ _ ha)
  · have : ((univ.filter fun p : Fin (t * a) × Fin (t * a) => p.1 = i).image d) ⊆ {(i : ℕ) / a} ×ˢ Finset.range t := by
      intro y hy
      obtain ⟨p, hp, rfl⟩ := Finset.mem_image.mp hy
      have hp := (Finset.mem_filter.mp hp).2
      exact Finset.mem_product.mpr ⟨by simp [d, hp], Finset.mem_range.mpr (small p.2)⟩
    simpa using Finset.card_le_card this
  · have : ((univ.filter fun p : Fin (t * a) × Fin (t * a) => p.2 = k).image d) ⊆ Finset.range t ×ˢ {(k : ℕ) / a} := by
      intro y hy
      obtain ⟨p, hp, rfl⟩ := Finset.mem_image.mp hy
      have hp := (Finset.mem_filter.mp hp).2
      exact Finset.mem_product.mpr ⟨Finset.mem_range.mpr (small p.1), by simp [d, hp]⟩
    simpa using Finset.card_le_card this
  · simp only [Fintype.card_prod, Fintype.card_fin]; ring

end Uia
