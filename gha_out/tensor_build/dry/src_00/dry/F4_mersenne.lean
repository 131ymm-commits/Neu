import Tensor

/-! TENSOR
row: InfPrimes
plan: F4
domain: groups
ns: Tensor.Cells.InfPrimes.GroupsMersenne
thm: Tensor.Cells.InfPrimes.GroupsMersenne.cell
idea: порядок двойки по модулю простого делителя q числа Мерсенна 2^p - 1 равен p и делит q - 1 (Лагранж)
source: Aigner, Ziegler, «Proofs from THE BOOK», гл. 1 [по памяти]
expect: accept
-/

namespace Tensor.Cells.InfPrimes.GroupsMersenne

/-- Для простого `p` наименьший простой делитель `q` числа `2^p - 1` больше `p`: порядок
двойки в группе `(ZMod q)ˣ` равен `p` и по теореме Лагранжа делит порядок группы `q - 1`. -/
theorem bigger (p : ℕ) (hp : p.Prime) : ∃ q, p < q ∧ q.Prime := by
  have h22 : 2 ^ 2 ≤ 2 ^ p := by
    first
      | exact Nat.pow_le_pow_right (by norm_num) hp.two_le
      | exact Nat.pow_le_pow_of_le_right (by norm_num) hp.two_le
      | exact pow_le_pow_right₀ (by norm_num) hp.two_le
  have h4 : 4 ≤ 2 ^ p := le_trans (by norm_num) h22
  have hm : 2 ^ p - 1 ≠ 1 := by omega
  obtain ⟨q, hq_def⟩ : ∃ q, q = Nat.minFac (2 ^ p - 1) := ⟨_, rfl⟩
  have hq : q.Prime := by rw [hq_def]; exact Nat.minFac_prime hm
  have hqd : q ∣ 2 ^ p - 1 := by rw [hq_def]; exact Nat.minFac_dvd _
  haveI : Fact q.Prime := ⟨hq⟩
  -- 2^p = 1 в ZMod q
  have hpow : (2 : ZMod q) ^ p = 1 := by
    have h0 : ((2 ^ p - 1 : ℕ) : ZMod q) = 0 := by
      first
        | exact (CharP.cast_eq_zero_iff (ZMod q) q _).mpr hqd
        | exact (ZMod.natCast_zmod_eq_zero_iff_dvd _ _).mpr hqd
        | exact (ZMod.natCast_eq_zero_iff_dvd _ _).mpr hqd
    have h1 : 1 ≤ 2 ^ p := by omega
    rw [Nat.cast_sub h1] at h0
    push_cast at h0
    exact sub_eq_zero.mp h0
  -- двойка обратима в ZMod q: иначе 2^p = 0
  have h2ne : (2 : ZMod q) ≠ 0 := by
    intro h
    rw [h] at hpow
    first
      | exact zero_ne_one ((zero_pow hp.ne_zero).symm.trans hpow)
      | simp [hp.ne_zero] at hpow
  obtain ⟨u, hu⟩ : ∃ u : (ZMod q)ˣ, (u : ZMod q) = 2 := ⟨Units.mk0 2 h2ne, Units.val_mk0 h2ne⟩
  have hupow : u ^ p = 1 := by
    apply Units.ext
    first
      | rw [Units.val_pow_eq_pow_val, hu, hpow, Units.val_one]
      | simp [hu, hpow]
  -- порядок u равен p: он делит простое p и не равен 1
  have hord : orderOf u = p := by
    rcases (Nat.dvd_prime hp).mp (orderOf_dvd_of_pow_eq_one hupow) with h | h
    · exfalso
      have h1 : u = 1 := orderOf_eq_one_iff.mp h
      have h21 : (2 : ZMod q) = 1 := by rw [← hu, h1, Units.val_one]
      have h10 : (1 : ZMod q) = 0 := by linear_combination h21
      exact one_ne_zero h10
    · exact h
  -- Лагранж: порядок элемента делит порядок группы (ZMod q)ˣ, а он равен q - 1
  have hdvd : p ∣ q - 1 := by
    first
      | (have hl : orderOf u ∣ Fintype.card (ZMod q)ˣ := orderOf_dvd_card; rw [hord, ZMod.card_units q] at hl; exact hl)
      | (have hl := orderOf_dvd_natCard u; rw [hord, Nat.card_eq_fintype_card, ZMod.card_units q] at hl; exact hl)
  have hq1 : 1 < q := hq.one_lt
  have hle : p ≤ q - 1 := Nat.le_of_dvd (by omega) hdvd
  exact ⟨q, by omega, hq⟩

theorem cell : Tensor.Rows.InfPrimes := by
  intro n
  induction n with
  | zero => exact ⟨2, Nat.zero_le _, Nat.prime_two⟩
  | succ k ih =>
    obtain ⟨p, hkp, hp⟩ := ih
    obtain ⟨q, hpq, hq⟩ := bigger p hp
    exact ⟨q, by omega, hq⟩

end Tensor.Cells.InfPrimes.GroupsMersenne
