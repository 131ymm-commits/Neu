import Tensor

/-! TENSOR
row: Wilson
plan: W3
domain: fields
ns: Tensor.Cells.Wilson.W3
thm: Tensor.Cells.Wilson.W3.cell
idea: в поле ZMod p каждый ненулевой элемент — корень X^(p−1) − 1 (малая теорема Ферма для поля); многочлен приведённый степени p − 1 и делится на приведённое ∏ (X − a) той же степени, значит равен ему; значение в нуле: −1 = (−1)^(p−1) · ∏ a
source: доказательство через разложение X^(p−1) − 1 над полем из p элементов [по памяти]
expect: accept
-/

namespace Tensor.Cells.Wilson.W3

open Polynomial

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
/-- Для нечётного простого `p`: `X^(p−1) − 1 = ∏ (X − a)` по ненулевым `a` в `ZMod p`;
подстановка нуля даёт `∏ a = −1`. -/
theorem prod_nonzero (p : ℕ) [Fact p.Prime] (hp2 : p ≠ 2) :
    ∏ x ∈ (Finset.univ : Finset (ZMod p)).erase 0, x = -1 := by
  have hp : p.Prime := Fact.out
  have hp1 : p - 1 ≠ 0 := by
    have := hp.two_le
    omega
  obtain ⟨s, hs⟩ : ∃ s : Finset (ZMod p), s = (Finset.univ : Finset (ZMod p)).erase 0 :=
    ⟨_, rfl⟩
  rw [← hs]
  have hPmon : (X ^ (p - 1) - C (1 : ZMod p)).Monic := Polynomial.monic_X_pow_sub_C 1 hp1
  have hP0 : (X ^ (p - 1) - C (1 : ZMod p)) ≠ 0 := hPmon.ne_zero
  have hQmon : (∏ a ∈ s, (X - C a)).Monic :=
    Polynomial.monic_prod_of_monic _ _ (fun a _ => Polynomial.monic_X_sub_C a)
  -- каждый ненулевой элемент поля — корень X^(p−1) − 1
  have hle : s.val ≤ (X ^ (p - 1) - C (1 : ZMod p)).roots := by
    rw [Multiset.le_iff_subset s.nodup]
    intro a ha
    have ha' : a ∈ s := Finset.mem_val.mp ha
    rw [hs] at ha'
    have ha0 : a ≠ 0 := (Finset.mem_erase.mp ha').1
    rw [Polynomial.mem_roots hP0, Polynomial.IsRoot.def]
    simp only [Polynomial.eval_sub, Polynomial.eval_pow, Polynomial.eval_X, Polynomial.eval_C]
    rw [ZMod.pow_card_sub_one_eq_one ha0, sub_self]
  have hdvd : (∏ a ∈ s, (X - C a)) ∣ (X ^ (p - 1) - C (1 : ZMod p)) :=
    (Multiset.prod_X_sub_C_dvd_iff_le_roots hP0 s.val).mpr hle
  have hcard : s.card = p - 1 := by
    rw [hs, Finset.card_erase_of_mem (Finset.mem_univ _), Finset.card_univ, ZMod.card]
  have hdeg : (X ^ (p - 1) - C (1 : ZMod p)).natDegree ≤ (∏ a ∈ s, (X - C a)).natDegree := by
    first
      | (apply le_of_eq
         rw [Polynomial.natDegree_X_pow_sub_C, Polynomial.natDegree_finsetProd_X_sub_C_eq_card,
           hcard])
      | (simp [hcard])
  have heq : X ^ (p - 1) - C (1 : ZMod p) = ∏ a ∈ s, (X - C a) :=
    Polynomial.eq_of_monic_of_dvd_of_natDegree_le hQmon hPmon hdvd hdeg
  -- значение в нуле
  have hev := congrArg (Polynomial.eval (0 : ZMod p)) heq
  simp only [Polynomial.eval_sub, Polynomial.eval_pow, Polynomial.eval_X, Polynomial.eval_C,
    Polynomial.eval_prod, zero_sub] at hev
  rw [zero_pow hp1, zero_sub, Finset.prod_neg, hcard] at hev
  have heven : Even (p - 1) := by
    rcases hp.eq_two_or_odd' with h | ⟨k, hk⟩
    · exact absurd h hp2
    · exact ⟨k, by omega⟩
  rw [heven.neg_one_pow, one_mul] at hev
  exact hev.symm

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

end Tensor.Cells.Wilson.W3
