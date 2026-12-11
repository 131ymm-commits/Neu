import Tensor

/-! TENSOR
row: FermatLittle
plan: F5
domain: nt
ns: Tensor.Cells.FermatLittle.F5
thm: Tensor.Cells.FermatLittle.F5.cell
idea: перестановка: умножение на u = a mod p переставляет единицы (ZMod p)ˣ, поэтому ∏ (u·x) = ∏ x, то есть u^(p−1)·∏ x = ∏ x и u^(p−1) = 1
source: Айвори [по памяти]
expect: accept
-/

namespace Tensor.Cells.FermatLittle.F5

open BigOperators

theorem cell : Tensor.Rows.FermatLittle := by
  intro p a hp
  haveI := Fact.mk hp
  rw [← ZMod.natCast_eq_natCast_iff]
  push_cast
  by_cases ha : (a : ZMod p) = 0
  · rw [ha, zero_pow hp.ne_zero]
  · obtain ⟨u, hu⟩ : ∃ u : (ZMod p)ˣ, (u : ZMod p) = a := ⟨Units.mk0 _ ha, rfl⟩
    -- умножение на u — перестановка группы единиц: ∏ (u·x) = ∏ x
    have hprod : ∏ x : (ZMod p)ˣ, u * x = ∏ x : (ZMod p)ˣ, x :=
      Fintype.prod_equiv (Equiv.mulLeft u) (fun x => u * x) (fun x => x)
        (fun x => by first | rfl | simp)
    -- число единиц p − 1 (тип записан здесь, чтобы экземпляр Fintype совпал с тем, что в hprod)
    have hcard : Fintype.card (ZMod p)ˣ = p - 1 := ZMod.card_units p
    -- левая часть: u^|G| · ∏ x, и |G| = p − 1
    rw [Finset.prod_mul_distrib, Finset.prod_const, Finset.card_univ, hcard,
      mul_eq_right] at hprod
    have h1 : (a : ZMod p) ^ (p - 1) = 1 := by
      have h := congrArg Units.val hprod
      first
        | (rw [Units.val_pow_eq_pow_val, hu, Units.val_one] at h; exact h)
        | simpa [hu] using h
    calc (a : ZMod p) ^ p = (a : ZMod p) ^ (p - 1 + 1) := by rw [Nat.sub_add_cancel hp.one_le]
      _ = (a : ZMod p) ^ (p - 1) * a := pow_succ _ _
      _ = a := by rw [h1, one_mul]

end Tensor.Cells.FermatLittle.F5
