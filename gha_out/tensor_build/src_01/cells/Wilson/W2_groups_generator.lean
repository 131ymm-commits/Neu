import Tensor

/-! TENSOR
row: Wilson
plan: W2
domain: groups
ns: Tensor.Cells.Wilson.W2
thm: Tensor.Cells.Wilson.W2.cell
idea: группа (ZMod p)ˣ циклическая; для образующей g порядка p − 1 = 2m произведение всех ненулевых вычетов есть произведение g^k по k < p − 1, то есть g^(m(2m − 1)); g^m = −1, потому что (g^m)² = 1 и g^m ≠ 1, а показатель 2m − 1 нечётен
source: доказательство через первообразный корень [по памяти]
expect: accept
-/

namespace Tensor.Cells.Wilson.W2

/-- `(p − 1)!` в `ZMod p` — произведение всех ненулевых вычетов: `k ↦ k mod p` — биекция
`{1, …, p − 1}` на ненулевые вычеты, обратная — `ZMod.val`. -/
theorem fact_eq (p : ℕ) [Fact p.Prime] :
    (((p - 1).factorial : ℕ) : ZMod p) = ∏ x ∈ (Finset.univ : Finset (ZMod p)).erase 0, x := by
  have hp : p.Prime := Fact.out
  rw [← Finset.prod_Ico_id_eq_factorial, Nat.sub_add_cancel hp.one_le, Nat.cast_prod]
  apply Finset.prod_nbij' (fun k : ℕ => (k : ZMod p)) (fun x : ZMod p => x.val)
  · intro k hk
    have hk' := Finset.mem_Ico.mp hk
    have hne : (k : ZMod p) ≠ 0 := by
      intro h
      rw [ZMod.natCast_eq_zero_iff] at h
      have := Nat.le_of_dvd (by omega) h
      omega
    exact Finset.mem_erase.mpr ⟨hne, Finset.mem_univ _⟩
  · intro x hx
    have hx0 : x ≠ 0 := (Finset.mem_erase.mp hx).1
    have hv : x.val ≠ 0 := fun h => hx0 ((ZMod.val_eq_zero x).mp h)
    have hlt : x.val < p := ZMod.val_lt x
    exact Finset.mem_Ico.mpr ⟨by omega, hlt⟩
  · intro k hk
    have hk' := Finset.mem_Ico.mp hk
    show ((k : ZMod p)).val = k
    rw [ZMod.val_natCast]
    exact Nat.mod_eq_of_lt hk'.2
  · intro x _
    exact ZMod.natCast_zmod_val x
  · intro k _
    rfl
/-- Для нечётного простого `p` произведение всех ненулевых вычетов равно `−1`: они суть
степени `g^k`, `k < p − 1`, образующей `g` циклической группы `(ZMod p)ˣ`. -/
theorem prod_nonzero (p : ℕ) [Fact p.Prime] (hp2 : p ≠ 2) :
    ∏ x ∈ (Finset.univ : Finset (ZMod p)).erase 0, x = -1 := by
  have hp : p.Prime := Fact.out
  obtain ⟨g, hg⟩ := IsCyclic.exists_generator (α := (ZMod p)ˣ)
  have hord : orderOf g = p - 1 := by
    first
      | (rw [orderOf_eq_card_of_forall_mem_zpowers hg, Nat.card_eq_fintype_card, ZMod.card_units p])
      | (rw [orderOf_eq_card_of_forall_mem_zpowers hg, Nat.card_eq_fintype_card]
         convert ZMod.card_units p using 2)
  obtain ⟨m, hm⟩ : ∃ m, p - 1 = 2 * m := by
    rcases hp.eq_two_or_odd' with h | ⟨k, hk⟩
    · exact absurd h hp2
    · exact ⟨k, by omega⟩
  have hm0 : 0 < m := by
    have := hp.two_le
    omega
  -- ненулевые вычеты — степени образующей
  have hprod : ∏ k ∈ Finset.range (p - 1), ((g ^ k : (ZMod p)ˣ) : ZMod p) =
      ∏ x ∈ (Finset.univ : Finset (ZMod p)).erase 0, x := by
    refine Finset.prod_bij (fun k _ => ((g ^ k : (ZMod p)ˣ) : ZMod p)) ?_ ?_ ?_ ?_
    · intro k _
      exact Finset.mem_erase.mpr ⟨Units.ne_zero _, Finset.mem_univ _⟩
    · intro a ha b hb hab
      have hab' : ((g ^ a : (ZMod p)ˣ) : ZMod p) = ((g ^ b : (ZMod p)ˣ) : ZMod p) := hab
      have ha' : a ∈ Set.Iio (orderOf g) :=
        Set.mem_Iio.mpr (by rw [hord]; exact Finset.mem_range.mp ha)
      have hb' : b ∈ Set.Iio (orderOf g) :=
        Set.mem_Iio.mpr (by rw [hord]; exact Finset.mem_range.mp hb)
      exact pow_injOn_Iio_orderOf ha' hb' (Units.ext hab')
    · intro y hy
      have hy0 : y ≠ 0 := (Finset.mem_erase.mp hy).1
      have hmem := mem_zpowers_iff_mem_range_orderOf.mp (hg (Units.mk0 y hy0))
      obtain ⟨k, hk, hgk⟩ := Finset.mem_image.mp hmem
      have hgk' : g ^ k = Units.mk0 y hy0 := hgk
      refine ⟨k, ?_, ?_⟩
      · rw [← hord]
        exact hk
      · show ((g ^ k : (ZMod p)ˣ) : ZMod p) = y
        rw [hgk', Units.val_mk0]
    · intro k _
      rfl
  -- сумма показателей: 0 + 1 + … + (2m − 1) = m(2m − 1)
  have hsum : ∑ k ∈ Finset.range (p - 1), k = m * (2 * m - 1) := by
    have h := Finset.sum_range_id_mul_two (p - 1)
    have h2 : (p - 1) * (p - 1 - 1) = m * (2 * m - 1) * 2 := by
      rw [hm]
      first
        | ring
        | simp only [mul_comm, mul_assoc, mul_left_comm]
    omega
  -- g^m = −1: квадрат равен единице, сам элемент — нет
  have hsq : g ^ m * g ^ m = 1 := by
    rw [← pow_add, show m + m = orderOf g by omega, pow_orderOf_eq_one]
  have hne : g ^ m ≠ 1 := pow_ne_one_of_lt_orderOf (by omega) (by omega)
  have hgm : ((g : ZMod p)) ^ m = -1 := by
    have h1 : ((g : ZMod p) ^ m) * ((g : ZMod p) ^ m) = 1 := by
      rw [← Units.val_pow_eq_pow_val, ← Units.val_mul, hsq, Units.val_one]
    rcases mul_self_eq_one_iff.mp h1 with h | h
    · exfalso
      apply hne
      apply Units.ext
      rw [Units.val_pow_eq_pow_val, h, Units.val_one]
    · exact h
  rw [← hprod]
  simp only [Units.val_pow_eq_pow_val]
  rw [Finset.prod_pow_eq_pow_sum, hsum, pow_mul, hgm]
  exact Odd.neg_one_pow ⟨m - 1, by omega⟩

theorem cell : Tensor.Rows.Wilson := by
  intro p hp
  by_cases hp2 : p = 2
  · subst hp2
    first
      | decide
      | exact ⟨1, rfl⟩
      | norm_num [Nat.factorial]
  · haveI := Fact.mk hp
    rw [← ZMod.natCast_eq_zero_iff, Nat.cast_add, Nat.cast_one, fact_eq p, prod_nonzero p hp2]
    ring

end Tensor.Cells.Wilson.W2
