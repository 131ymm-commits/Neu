import Tensor

/-! TENSOR
row: Sqrt2
plan: S2
domain: order
ns: Tensor.Cells.Sqrt2.S2
thm: Tensor.Cells.Sqrt2.S2.cell
idea: наименьшее решение и тождество: возьмём наименьший b > 0 с решением (минимум вполне фундированного порядка); из b < a < 2b и (2b − a)² = 2(a − b)² получается решение с меньшим b
source: Тенненбаум; Конвей [по памяти]
expect: accept
-/

namespace Tensor.Cells.Sqrt2.S2

/-- Положительные `b`, для которых есть `a` с `a² = 2b²`. -/
def sols : Set ℕ := {b | 0 < b ∧ ∃ a, a ^ 2 = 2 * b ^ 2}

/-- Порядок `<` на ℕ вполне фундирован. -/
theorem wf : WellFounded (fun x y : ℕ => x < y) := wellFounded_lt

/-- Шаг Тенненбаума: из решения `(a, b)` с `b > 0` — решение с меньшим положительным `b`.
При `a = b + y`, `b = y + z` тождество `(2y + z)² = 2(y + z)²` даёт `z² = 2y²`, и `0 < y < b`. -/
theorem step (a b : ℕ) (hb : 0 < b) (hab : a ^ 2 = 2 * b ^ 2) : ∃ b', b' ∈ sols ∧ b' < b := by
  have hb2 : 0 < b ^ 2 := pow_pos hb 2
  have h1 : b < a := by
    by_contra h
    push_neg at h
    have h3 : a ^ 2 ≤ b ^ 2 := Nat.pow_le_pow_left h 2
    omega
  have h2 : a < 2 * b := by
    by_contra h
    push_neg at h
    have h3 : (2 * b) ^ 2 ≤ a ^ 2 := Nat.pow_le_pow_left h 2
    have h4 : (2 * b) ^ 2 = 4 * b ^ 2 := by ring
    omega
  obtain ⟨y, rfl⟩ : ∃ y, a = b + y := ⟨a - b, by omega⟩
  obtain ⟨z, rfl⟩ : ∃ z, b = y + z := ⟨b - y, by omega⟩
  refine ⟨y, ⟨by omega, z, ?_⟩, by omega⟩
  first
    | linarith
    | nlinarith [hab]
    | (ring_nf at hab ⊢; omega)

theorem cell : Tensor.Rows.Sqrt2 := by
  intro a b hab
  by_contra hb
  have hne : sols.Nonempty := ⟨b, Nat.pos_of_ne_zero hb, a, hab⟩
  -- наименьший элемент множества решений
  obtain ⟨hpos, a₀, ha₀⟩ := wf.min_mem sols hne
  obtain ⟨b', hb'mem, hb'lt⟩ := step a₀ _ hpos ha₀
  -- решение меньше наименьшего — противоречие
  exact wf.not_lt_min sols hb'mem hb'lt

end Tensor.Cells.Sqrt2.S2
