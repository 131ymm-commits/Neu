import Tensor

/-! TENSOR
row: FermatLittle
plan: F3
domain: rings
ns: Tensor.Cells.FermatLittle.F3
thm: Tensor.Cells.FermatLittle.F3.cell
idea: бином как аддитивность Фробениуса: в кольце характеристики p (x + y)ᵖ = xᵖ + yᵖ, поэтому (x + 1)ᵖ = xᵖ + 1 в ZMod p; индукция по a
source: классическое [по памяти]
expect: accept
-/

namespace Tensor.Cells.FermatLittle.F3

theorem cell : Tensor.Rows.FermatLittle := by
  intro p a hp
  haveI := Fact.mk hp
  rw [← ZMod.natCast_eq_natCast_iff]
  push_cast
  induction a with
  | zero => rw [Nat.cast_zero, zero_pow hp.ne_zero]
  | succ n ih => rw [Nat.cast_succ, add_pow_char, one_pow, ih]

end Tensor.Cells.FermatLittle.F3
