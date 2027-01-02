import Tensor

/-! TENSOR
row: FermatLittle
plan: F2
domain: comb
ns: Tensor.Cells.FermatLittle.F2
thm: Tensor.Cells.FermatLittle.F2.cell
idea: бином: в разложении (x + 1)ᵖ средние коэффициенты C(p, k), 0 < k < p, делятся на p, поэтому (x + 1)ᵖ ≡ xᵖ + 1; индукция по a
source: классическое (Лейбниц, Эйлер) [по памяти]
expect: accept
-/

namespace Tensor.Cells.FermatLittle.F2

/-- Бином по модулю `p`: `(x + 1)ᵖ = xᵖ + 1` в `ZMod p` — средние биномиальные коэффициенты
`C(p, k)`, `0 < k < p`, делятся на `p`. -/
theorem binom (p : ℕ) (hp : p.Prime) (x : ZMod p) : (x + 1) ^ p = x ^ p + 1 := by
  rw [add_pow, Finset.sum_eq_add p 0 hp.ne_zero]
  · simp
  · intro c hc hcne
    have hcp : c < p + 1 := Finset.mem_range.mp hc
    have hdvd : p ∣ p.choose c := hp.dvd_choose_self hcne.2 (by omega)
    have hz : ((p.choose c : ℕ) : ZMod p) = 0 := (ZMod.natCast_eq_zero_iff _ _).mpr hdvd
    rw [hz, mul_zero]
  · intro h
    exact absurd (Finset.mem_range.mpr (by omega)) h
  · intro h
    exact absurd (Finset.mem_range.mpr (by omega)) h

theorem cell : Tensor.Rows.FermatLittle := by
  intro p a hp
  rw [← ZMod.natCast_eq_natCast_iff]
  push_cast
  induction a with
  | zero => rw [Nat.cast_zero, zero_pow hp.ne_zero]
  | succ n ih => rw [Nat.cast_succ, binom p hp, ih]

end Tensor.Cells.FermatLittle.F2
