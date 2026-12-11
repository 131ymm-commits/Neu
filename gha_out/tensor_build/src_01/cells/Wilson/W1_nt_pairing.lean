import Tensor

/-! TENSOR
row: Wilson
plan: W1
domain: nt
ns: Tensor.Cells.Wilson.W1
thm: Tensor.Cells.Wilson.W1.cell
idea: пары «вычет — обратный»: (p − 1)! ≡ произведению всех ненулевых вычетов; вычеты, кроме ±1, разбиваются на пары x, x⁻¹ с произведением 1 (x = x⁻¹ только при x² = 1, то есть x = ±1), остаётся −1
source: Гаусс, «Арифметические исследования» [по памяти]
expect: accept
-/

namespace Tensor.Cells.Wilson.W1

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

/-- Произведение всех ненулевых вычетов по простому модулю равно `−1`: вычеты, кроме `−1`,
разбиваются инволюцией `x ↦ x⁻¹` на пары с произведением `1`; неподвижна только `1`. -/
theorem prod_nonzero (p : ℕ) [Fact p.Prime] :
    ∏ x ∈ (Finset.univ : Finset (ZMod p)).erase 0, x = -1 := by
  have hm1 : (-1 : ZMod p) ∈ (Finset.univ : Finset (ZMod p)).erase 0 :=
    Finset.mem_erase.mpr ⟨neg_ne_zero.mpr one_ne_zero, Finset.mem_univ _⟩
  rw [← Finset.mul_prod_erase _ _ hm1]
  suffices h : ∏ x ∈ ((Finset.univ : Finset (ZMod p)).erase 0).erase (-1), x = 1 by
    rw [h, mul_one]
  refine Finset.prod_involution (fun x _ => x⁻¹) (fun x hx => ?_) (fun x hx hx1 => ?_)
    (fun x hx => ?_) (fun x _ => inv_inv x)
  · -- x · x⁻¹ = 1
    have hx0 : x ≠ 0 := (Finset.mem_erase.mp (Finset.mem_erase.mp hx).2).1
    exact mul_inv_cancel₀ hx0
  · -- x⁻¹ = x ⇒ x² = 1 ⇒ x = ±1
    intro hinv
    have hinv' : x⁻¹ = x := hinv
    have hxm1 : x ≠ -1 := (Finset.mem_erase.mp hx).1
    have hx0 : x ≠ 0 := (Finset.mem_erase.mp (Finset.mem_erase.mp hx).2).1
    have hsq : x * x = 1 := by
      calc x * x = x * x⁻¹ := by rw [hinv']
        _ = 1 := mul_inv_cancel₀ hx0
    rcases mul_self_eq_one_iff.mp hsq with h | h
    · exact hx1 h
    · exact hxm1 h
  · -- x⁻¹ снова ненулевой и не равен −1
    have hxm1 : x ≠ -1 := (Finset.mem_erase.mp hx).1
    have hx0 : x ≠ 0 := (Finset.mem_erase.mp (Finset.mem_erase.mp hx).2).1
    refine Finset.mem_erase.mpr ⟨?_, Finset.mem_erase.mpr ⟨inv_ne_zero hx0, Finset.mem_univ _⟩⟩
    intro h
    have h' : x⁻¹ = -1 := h
    apply hxm1
    have h'' := congrArg (fun y : ZMod p => y⁻¹) h'
    simp only [inv_inv, inv_neg, inv_one] at h''
    exact h''

theorem cell : Tensor.Rows.Wilson := by
  intro p hp
  haveI := Fact.mk hp
  rw [← ZMod.natCast_eq_zero_iff, Nat.cast_add, Nat.cast_one, fact_eq p, prod_nonzero p]
  ring

end Tensor.Cells.Wilson.W1
