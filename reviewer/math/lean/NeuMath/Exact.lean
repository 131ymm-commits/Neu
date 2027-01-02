import Mathlib

/-!
# Точная проверка перестановкой

Полного перебора перестановок для точного уровня не нужно: хватает любой их конечной группы.
-/

namespace Neu

open Finset

open Classical in
/-- **Точный уровень на группе.** Если верно, что перестановки группы `G` ничего не меняют, то все `h • x` равновозможны.
Уровень значимости у `h • x` — доля `g`, у которых счёт не меньше. Не больше чем у `k` из `|G|` случаев этот уровень
не выше `k / |G|`. -/
theorem exact_level {G X : Type*} [Group G] [Fintype G] [MulAction G X] (score : X → ℝ) (x : X) (k : ℕ) :
    #{h : G | #{g : G | score (h • x) ≤ score (g • h • x)} ≤ k} ≤ k := by
  have same : ∀ h : G, #{g : G | score (h • x) ≤ score (g • h • x)} = #{g : G | score (h • x) ≤ score (g • x)} := by
    intro h
    refine card_equiv (Equiv.mulRight h) fun g => ?_
    simp [mul_smul]
  simp only [same]
  by_contra hk
  rw [not_le] at hk
  obtain ⟨h, hA, hmin⟩ := exists_min_image {h : G | #{g : G | score (h • x) ≤ score (g • x)} ≤ k}
    (fun h => score (h • x)) (card_pos.mp (by omega))
  have sub : ({h : G | #{g : G | score (h • x) ≤ score (g • x)} ≤ k} : Finset G) ⊆
      ({g : G | score (h • x) ≤ score (g • x)} : Finset G) := fun g hg => by simpa using hmin g hg
  have big := card_le_card sub
  have small := (mem_filter.mp hA).2
  omega

end Neu
