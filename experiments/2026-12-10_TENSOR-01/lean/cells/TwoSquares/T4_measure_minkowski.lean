import Tensor

/-! TENSOR
row: TwoSquares
plan: T4
domain: measure
ns: Tensor.Cells.TwoSquares.T4
thm: Tensor.Cells.TwoSquares.T4.cell
idea: Минковский: при s² ≡ −1 (mod p) решётка с базисом (1, s), (0, p) имеет кообъём p; замкнутый квадрат |u|, |w| ≤ √p выпукл, симметричен, компактен, его площадь 4p = 2²·p, поэтому в нём есть ненулевая точка решётки (u, w); для неё p ∣ u² + w² и 0 < u² + w² ≤ 2p, а u² + w² = 2p дало бы u² = p
source: Минковский [по памяти]
expect: accept
-/

namespace Tensor.Cells.TwoSquares.T4

open MeasureTheory Module Submodule

theorem cell : Tensor.Rows.TwoSquares := by
  intro p hp hp4
  haveI := Fact.mk hp
  -- s² ≡ −1 (mod p)
  obtain ⟨x, hx⟩ : IsSquare (-1 : ZMod p) := ZMod.exists_sq_eq_neg_one_iff.mpr (by omega)
  obtain ⟨s, hsx⟩ : ∃ s : ℕ, (s : ZMod p) = x := ⟨x.val, ZMod.natCast_zmod_val x⟩
  have hmod : (((s : ℤ) ^ 2 + 1 : ℤ) : ZMod p) = 0 := by
    push_cast
    linear_combination ((s : ZMod p) + x) * hsx - hx
  obtain ⟨m, hm⟩ := (ZMod.intCast_zmod_eq_zero_iff_dvd _ p).mp hmod
  have hp0 : (p : ℝ) ≠ 0 := by exact_mod_cast hp.ne_zero
  have hppos : (0 : ℝ) < p := by exact_mod_cast hp.pos
  have hp' : (0 : ℤ) < p := by exact_mod_cast hp.pos
  -- базис решётки: (1, s) и (0, p)
  have hli : LinearIndependent ℝ ![(![1, (s : ℝ)] : Fin 2 → ℝ), ![0, (p : ℝ)]] := by
    refine LinearIndependent.pair_iff.mpr fun a c h => ?_
    have h0 : a = 0 := by simpa using congrFun h 0
    have h1 : a * (s : ℝ) + c * p = 0 := by simpa using congrFun h 1
    refine ⟨h0, ?_⟩
    rw [h0, zero_mul, zero_add] at h1
    exact (mul_eq_zero.mp h1).resolve_right hp0
  obtain ⟨b, hb⟩ : ∃ b : Basis (Fin 2) ℝ (Fin 2 → ℝ),
      ⇑b = ![(![1, (s : ℝ)] : Fin 2 → ℝ), ![0, (p : ℝ)]] :=
    ⟨basisOfLinearIndependentOfCardEqFinrank hli (by simp),
      coe_basisOfLinearIndependentOfCardEqFinrank _ _⟩
  -- кообъём решётки — определитель базиса, то есть p
  have hdet : (Matrix.of ⇑b).det = p := by
    rw [hb, Matrix.det_fin_two_of]
    ring
  have h_fund := ZSpan.isAddFundamentalDomain' b volume
  have : Countable (span ℤ (Set.range b)).toAddSubgroup := by
    change Countable (span ℤ (Set.range b))
    infer_instance
  -- тело: замкнутый квадрат |u|, |w| ≤ √p (шар нормы максимума)
  have h_symm : ∀ y ∈ Metric.closedBall (0 : Fin 2 → ℝ) (Real.sqrt p),
      -y ∈ Metric.closedBall (0 : Fin 2 → ℝ) (Real.sqrt p) := by
    intro y hy
    rw [mem_closedBall_zero_iff, norm_neg]
    exact mem_closedBall_zero_iff.mp hy
  have h_conv := convex_closedBall (0 : Fin 2 → ℝ) (Real.sqrt p)
  have h_cpt := isCompact_closedBall (0 : Fin 2 → ℝ) (Real.sqrt p)
  -- площадь квадрата 4p = 2² · кообъём
  have h_vol : volume (ZSpan.fundamentalDomain b) * 2 ^ finrank ℝ (Fin 2 → ℝ) ≤
      volume (Metric.closedBall (0 : Fin 2 → ℝ) (Real.sqrt p)) := by
    rw [ZSpan.volume_fundamentalDomain, hdet,
      Real.volume_pi_closedBall (0 : Fin 2 → ℝ) (Real.sqrt_nonneg (p : ℝ)),
      Module.finrank_fin_fun, Fintype.card_fin, abs_of_pos hppos]
    have h4 : (2 * Real.sqrt p) ^ 2 = (p : ℝ) * 2 ^ 2 := by
      rw [mul_pow, Real.sq_sqrt hppos.le]
      ring
    rw [h4, ENNReal.ofReal_mul hppos.le, ENNReal.ofReal_pow (by norm_num : (0 : ℝ) ≤ 2),
      ENNReal.ofReal_ofNat]
    all_goals exact le_rfl
  -- Минковский: ненулевая точка решётки в квадрате
  obtain ⟨⟨y, hy⟩, hy0, hyK⟩ :=
    exists_ne_zero_mem_lattice_of_measure_mul_two_pow_le_measure h_fund h_symm h_conv h_cpt h_vol
  have hyK' : y ∈ Metric.closedBall (0 : Fin 2 → ℝ) (Real.sqrt p) := hyK
  have hy0' : y ≠ 0 := fun h => hy0 (Subtype.ext h)
  rw [mem_toAddSubgroup] at hy
  obtain ⟨c, hc⟩ := (mem_span_range_iff_exists_fun ℤ).mp hy
  -- координаты: u = c₀, w = c₀·s + c₁·p
  have hy0c : y 0 = ((c 0 : ℤ) : ℝ) := by
    rw [← hc]
    simp [Fin.sum_univ_two, hb, zsmul_eq_mul]
  have hy1c : y 1 = ((c 0 * s + c 1 * p : ℤ) : ℝ) := by
    rw [← hc]
    simp [Fin.sum_univ_two, hb, zsmul_eq_mul]
  have hK := (pi_norm_le_iff_of_nonneg (Real.sqrt_nonneg (p : ℝ))).mp
    (mem_closedBall_zero_iff.mp hyK')
  have hu_le : ((c 0 : ℤ) : ℝ) ^ 2 ≤ p := by
    have h := hK 0
    rw [Real.norm_eq_abs, hy0c] at h
    obtain ⟨h1, h2⟩ := abs_le.mp h
    have h3 := sq_le_sq' h1 h2
    rwa [Real.sq_sqrt hppos.le] at h3
  have hw_le : ((c 0 * s + c 1 * p : ℤ) : ℝ) ^ 2 ≤ p := by
    have h := hK 1
    rw [Real.norm_eq_abs, hy1c] at h
    obtain ⟨h1, h2⟩ := abs_le.mp h
    have h3 := sq_le_sq' h1 h2
    rwa [Real.sq_sqrt hppos.le] at h3
  have hu_le' : (c 0) ^ 2 ≤ (p : ℤ) := by exact_mod_cast hu_le
  have hw_le' : (c 0 * s + c 1 * p) ^ 2 ≤ (p : ℤ) := by exact_mod_cast hw_le
  -- точка ненулевая: u² + w² > 0
  have hnz : (c 0) ^ 2 + (c 0 * s + c 1 * p) ^ 2 ≠ 0 := by
    intro h0
    obtain ⟨h1, h2⟩ := (add_eq_zero_iff_of_nonneg (sq_nonneg _) (sq_nonneg _)).mp h0
    have hu0 : c 0 = 0 := pow_eq_zero_iff two_ne_zero |>.mp h1
    have hw0 : c 0 * s + c 1 * p = 0 := pow_eq_zero_iff two_ne_zero |>.mp h2
    have hc1 : c 1 = 0 := by
      rw [hu0, zero_mul, zero_add] at hw0
      exact (mul_eq_zero.mp hw0).resolve_right (by exact_mod_cast hp.ne_zero)
    apply hy0'
    rw [← hc, Fin.sum_univ_two, hu0, hc1]
    simp
  have hpos : 0 < (c 0) ^ 2 + (c 0 * s + c 1 * p) ^ 2 :=
    lt_of_le_of_ne (by positivity) (Ne.symm hnz)
  -- p ∣ u² + w², так как w ≡ s·u и s² ≡ −1
  have hdvd : (p : ℤ) ∣ (c 0) ^ 2 + (c 0 * s + c 1 * p) ^ 2 :=
    ⟨(c 0) ^ 2 * m + 2 * c 0 * s * c 1 + (c 1) ^ 2 * p, by linear_combination (c 0) ^ 2 * hm⟩
  obtain ⟨q, hq⟩ := hdvd
  have hq1 : 0 < q := by nlinarith
  have hq2 : q ≤ 2 := by nlinarith
  -- u² + w² = 2p невозможно: тогда u² = p, а простое число — не квадрат
  have hq_eq : q = 1 := by
    rcases (show q = 1 ∨ q = 2 by omega) with h | h
    · exact h
    · exfalso
      rw [h] at hq
      have hu2 : (c 0) ^ 2 = p := by linarith
      have hn : (c 0).natAbs ^ 2 = p := by
        have h3 : (((c 0).natAbs : ℤ)) ^ 2 = (p : ℤ) := by
          rw [Int.natAbs_sq]
          exact hu2
        exact_mod_cast h3
      rcases hp.eq_one_or_self_of_dvd (c 0).natAbs ⟨(c 0).natAbs, by rw [← hn]; ring⟩ with h1 | h1
      · rw [h1] at hn
        have := hp.one_lt
        first
          | (simp at hn; omega)
          | nlinarith
      · rw [h1] at hn
        have h5 : p * p = p * 1 := by rw [mul_one, ← pow_two]; exact hn
        exact hp.one_lt.ne' (Nat.eq_of_mul_eq_mul_left hp.pos h5)
  rw [hq_eq, mul_one] at hq
  refine ⟨(c 0).natAbs, (c 0 * s + c 1 * p).natAbs, ?_⟩
  have h6 : (((c 0).natAbs : ℤ)) ^ 2 + (((c 0 * s + c 1 * p).natAbs : ℤ)) ^ 2 = (p : ℤ) := by
    rw [Int.natAbs_sq, Int.natAbs_sq]
    exact hq
  exact_mod_cast h6

end Tensor.Cells.TwoSquares.T4
