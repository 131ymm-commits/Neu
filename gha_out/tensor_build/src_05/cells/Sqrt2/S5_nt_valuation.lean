import Tensor

/-! TENSOR
row: Sqrt2
plan: S5
domain: nt
ns: Tensor.Cells.Sqrt2.S5
thm: Tensor.Cells.Sqrt2.S5.cell
idea: кратность двойки: в a² она чётна, в 2b² при b ≠ 0 — нечётна, поэтому a² = 2b² возможно только при b = 0
source: маршрут mathlib (irrational_sqrt_of_multiplicity_odd)
expect: accept
-/

namespace Tensor.Cells.Sqrt2.S5

theorem cell : Tensor.Rows.Sqrt2 := by
  intro a b h
  by_contra hb
  haveI : Fact (Nat.Prime 2) := ⟨Nat.prime_two⟩
  -- кратность двойки в обеих частях равенства
  have hv := congrArg (multiplicity 2) h
  rw [Nat.multiplicity_pow, Nat.multiplicity_mul two_ne_zero (pow_ne_zero 2 hb),
    Nat.multiplicity_pow, Nat.Prime.multiplicity_self] at hv
  -- 2·v(a) = 1 + 2·v(b): чётное число равно нечётному
  omega

end Tensor.Cells.Sqrt2.S5
