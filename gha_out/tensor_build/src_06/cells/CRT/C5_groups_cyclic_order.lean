import Tensor

/-! TENSOR
row: CRT
plan: C5
domain: groups
ns: Tensor.Cells.CRT.C5
thm: Tensor.Cells.CRT.C5.cell
idea: порядок элемента (1, 1) в ZMod m × ZMod n равен НОК(m, n) = m·n, то есть мощности группы; значит (1, 1) порождает всю группу, и (a, b) = k·(1, 1) — число k решает систему
source: через циклические группы [по памяти]
expect: accept
-/

namespace Tensor.Cells.CRT.C5

theorem cell : Tensor.Rows.CRT := by
  intro m n a b hmn
  rcases Nat.eq_zero_or_pos m with hm | hm
  · subst hm
    have hn : n = 1 := (Nat.coprime_zero_left n).mp hmn
    subst hn
    exact ⟨a, Nat.ModEq.refl a, Nat.modEq_one⟩
  rcases Nat.eq_zero_or_pos n with hn | hn
  · subst hn
    have hm1 : m = 1 := (Nat.coprime_zero_right m).mp hmn
    subst hm1
    exact ⟨b, Nat.modEq_one, Nat.ModEq.refl b⟩
  haveI : NeZero m := ⟨hm.ne'⟩
  haveI : NeZero n := ⟨hn.ne'⟩
  -- порядок (1, 1) — НОК порядков компонент, то есть m·n
  have hord : addOrderOf ((1, 1) : ZMod m × ZMod n) = m * n := by
    first
      | (rw [Prod.addOrderOf_mk, ZMod.addOrderOf_one, ZMod.addOrderOf_one]; exact Nat.Coprime.lcm_eq_mul hmn)
      | simp [Prod.addOrderOf_mk, ZMod.addOrderOf_one, Nat.Coprime.lcm_eq_mul hmn]
  -- циклическая подгруппа, порождённая (1, 1), имеет m·n элементов — это вся группа
  have htop : AddSubgroup.zmultiples ((1, 1) : ZMod m × ZMod n) = ⊤ := by
    apply AddSubgroup.eq_top_of_card_eq
    rw [Nat.card_zmultiples, Nat.card_prod, Nat.card_zmod, Nat.card_zmod]
    exact hord
  -- значит (a, b) — натуральное кратное (1, 1)
  have hmem : ((a : ZMod m), (b : ZMod n)) ∈ AddSubmonoid.multiples ((1, 1) : ZMod m × ZMod n) := by
    apply mem_multiples_iff_mem_zmultiples.mpr
    rw [htop]
    exact AddSubgroup.mem_top _
  obtain ⟨k, hk⟩ := (AddSubmonoid.mem_multiples_iff _ _).mp hmem
  have h1 : (k : ZMod m) = a := by
    have e := congrArg Prod.fst hk
    first
      | simpa using e
      | (rw [← nsmul_one]; exact e)
  have h2 : (k : ZMod n) = b := by
    have e := congrArg Prod.snd hk
    first
      | simpa using e
      | (rw [← nsmul_one]; exact e)
  exact ⟨k, (ZMod.natCast_eq_natCast_iff k a m).mp h1, (ZMod.natCast_eq_natCast_iff k b n).mp h2⟩

end Tensor.Cells.CRT.C5
