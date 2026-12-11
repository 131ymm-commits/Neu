import Tensor

/-! TENSOR
row: FermatLittle
plan: F1
domain: groups
ns: Tensor.Cells.FermatLittle.F1
thm: Tensor.Cells.FermatLittle.F1.cell
idea: Лагранж: ненулевой вычет a — элемент группы (ZMod p)ˣ порядка p − 1, поэтому a^(p − 1) = 1 (степень элемента в порядок группы — единица), откуда aᵖ = a; при a ≡ 0 обе части нули
source: Лагранж; Эйлер [по памяти]
expect: accept
-/

namespace Tensor.Cells.FermatLittle.F1

theorem cell : Tensor.Rows.FermatLittle := by
  intro p a hp
  haveI := Fact.mk hp
  rw [← ZMod.natCast_eq_natCast_iff]
  push_cast
  by_cases ha : (a : ZMod p) = 0
  · rw [ha, zero_pow hp.ne_zero]
  · -- a — единица группы (ZMod p)ˣ, её порядок p − 1; по Лагранжу u ^ |G| = 1
    have hu : (Units.mk0 (a : ZMod p) ha) ^ (p - 1) = 1 := by
      rw [← ZMod.card_units p]
      exact pow_card_eq_one
    have h1 : (a : ZMod p) ^ (p - 1) = 1 := by
      have h := congrArg Units.val hu
      simpa using h
    calc (a : ZMod p) ^ p = (a : ZMod p) ^ (p - 1 + 1) := by rw [Nat.sub_add_cancel hp.one_le]
      _ = (a : ZMod p) ^ (p - 1) * a := pow_succ _ _
      _ = a := by rw [h1, one_mul]

end Tensor.Cells.FermatLittle.F1
