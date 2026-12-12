import Tensor

/-! TENSOR
row: FTA
plan: A4
domain: analysis
ns: Tensor.Cells.FTA.A4
thm: Tensor.Cells.FTA.A4.cell
idea: д'Аламбер — Арган: |f| достигает минимума в z₀; если f(z₀) ≠ 0, то f(z) = f(z₀) + (z − z₀)^k·q(z) с q(z₀) ≠ 0, k ≥ 1; для ω с ω^k = −f(z₀)/q(z₀) и малого t > 0 оценка даёт |f(z₀ + tω)| ≤ |f(z₀)|·(1 − t^k/2) < |f(z₀)| — противоречие с минимумом
source: д'Аламбер, Арган [по памяти]
expect: accept
-/

namespace Tensor.Cells.FTA.A4

open Polynomial Filter Topology

theorem cell : Tensor.Rows.FTA := by
  intro f hf
  by_contra! hf'
  -- точка минимума |f|
  obtain ⟨z₀, hz₀⟩ := f.exists_forall_norm_le
  have hc : f.eval z₀ ≠ 0 := hf' z₀
  -- локальное разложение: f − f(z₀) = (X − z₀)^k · q, q(z₀) ≠ 0
  have hP0 : f - C (f.eval z₀) ≠ 0 := by
    intro h
    have hfc : f = C (f.eval z₀) := sub_eq_zero.mp h
    rw [hfc] at hf
    rw [degree_C hc] at hf
    exact lt_irrefl _ hf
  obtain ⟨q, hPq, hq⟩ :=
    (f - C (f.eval z₀)).exists_eq_pow_rootMultiplicity_mul_and_not_dvd hP0 z₀
  obtain ⟨k, hk⟩ : ∃ k, k = (f - C (f.eval z₀)).rootMultiplicity z₀ := ⟨_, rfl⟩
  rw [← hk] at hPq
  have hq0 : q.eval z₀ ≠ 0 := fun h => hq (dvd_iff_isRoot.mpr h)
  have hkpos : 0 < k := by
    rw [hk, rootMultiplicity_pos hP0]
    simp
  have heval : ∀ z, f.eval z = f.eval z₀ + (z - z₀) ^ k * q.eval z := by
    intro z
    have h := congrArg (eval z) hPq
    simp only [eval_sub, eval_C, eval_mul, eval_pow, eval_X] at h
    linear_combination h
  -- направление: ω^k = −f(z₀)/q(z₀); корень k-й степени — через комплексную степень
  obtain ⟨ω, hω⟩ : ∃ ω : ℂ, ω ^ k = -(f.eval z₀) / q.eval z₀ :=
    ⟨_, Complex.cpow_nat_inv_pow _ hkpos.ne'⟩
  have hq0n : 0 < ‖q.eval z₀‖ := norm_pos_iff.mpr hq0
  have hf0n : 0 < ‖f.eval z₀‖ := norm_pos_iff.mpr hc
  -- при малом t > 0 значение q(z₀ + tω) близко к q(z₀)
  have hcont : Tendsto (fun t : ℝ => q.eval (z₀ + (t : ℂ) * ω)) (𝓝[>] 0) (𝓝 (q.eval z₀)) := by
    have h1 : Continuous (fun t : ℝ => q.eval (z₀ + (t : ℂ) * ω)) := by
      first
        | fun_prop
        | exact q.continuous.comp (continuous_const.add (Complex.continuous_ofReal.mul continuous_const))
    have h2 := h1.tendsto 0
    first
      | (simp only [Complex.ofReal_zero, zero_mul, add_zero] at h2; exact h2.mono_left nhdsWithin_le_nhds)
      | simpa using h2.mono_left nhdsWithin_le_nhds
  -- тип t указан в связке: без него запись (t : ℂ) делает t комплексным (круг 5)
  have hev1 : ∀ᶠ (t : ℝ) in 𝓝[>] (0 : ℝ),
      q.eval (z₀ + (t : ℂ) * ω) ∈ Metric.ball (q.eval z₀) (‖q.eval z₀‖ / 2) :=
    hcont.eventually_mem (Metric.ball_mem_nhds _ (half_pos hq0n))
  have hev2 : ∀ᶠ (t : ℝ) in 𝓝[>] (0 : ℝ), t < 1 :=
    (eventually_lt_nhds (zero_lt_one : (0 : ℝ) < 1)).filter_mono nhdsWithin_le_nhds
  have hev3 : ∀ᶠ (t : ℝ) in 𝓝[>] (0 : ℝ), 0 < t := eventually_mem_nhdsWithin
  obtain ⟨t, ht1, ht2, ht3⟩ := (hev1.and (hev2.and hev3)).exists
  have hball : ‖q.eval (z₀ + (t : ℂ) * ω) - q.eval z₀‖ < ‖q.eval z₀‖ / 2 := by
    first
      | (rwa [Metric.mem_ball, dist_eq_norm] at ht1)
      | (have h := Metric.mem_ball.mp ht1; rwa [dist_eq_norm] at h)
  have htk : 0 < t ^ k := pow_pos ht3 k
  have htk1 : t ^ k < 1 := pow_lt_one₀ ht3.le ht2 hkpos.ne'
  -- f(z₀ + tω) = f(z₀)(1 − t^k) − t^k (f(z₀)/q(z₀)) (q(z₀ + tω) − q(z₀))
  have hzz : (z₀ + (t : ℂ) * ω) - z₀ = (t : ℂ) * ω := by ring
  have hfz : f.eval (z₀ + (t : ℂ) * ω) = f.eval z₀ * (1 - (t : ℂ) ^ k)
      - (t : ℂ) ^ k * (f.eval z₀ / q.eval z₀) * (q.eval (z₀ + (t : ℂ) * ω) - q.eval z₀) := by
    rw [heval (z₀ + (t : ℂ) * ω), hzz, mul_pow, hω]
    have hinv : (q.eval z₀)⁻¹ * q.eval z₀ = 1 := inv_mul_cancel₀ hq0
    linear_combination (-((t : ℂ) ^ k * f.eval z₀)) * hinv
  have hn1 : ‖(1 : ℂ) - (t : ℂ) ^ k‖ = 1 - t ^ k := by
    have h : (1 : ℂ) - (t : ℂ) ^ k = ((1 - t ^ k : ℝ) : ℂ) := by
      first
        | (simp; done)
        | (rw [Complex.ofReal_sub, Complex.ofReal_one, Complex.ofReal_pow])
    have hpos : 0 < 1 - t ^ k := by linarith
    rw [h, Complex.norm_real, Real.norm_eq_abs, abs_of_pos hpos]
  have hn2 : ‖(t : ℂ) ^ k‖ = t ^ k := by
    rw [norm_pow, Complex.norm_real, Real.norm_eq_abs, abs_of_pos ht3]
  -- оценка по неравенству треугольника
  have key : ‖f.eval (z₀ + (t : ℂ) * ω)‖ ≤ ‖f.eval z₀‖ * (1 - t ^ k)
      + t ^ k * (‖f.eval z₀‖ / ‖q.eval z₀‖) * ‖q.eval (z₀ + (t : ℂ) * ω) - q.eval z₀‖ := by
    rw [hfz]
    refine (norm_sub_le _ _).trans (le_of_eq ?_)
    simp only [norm_mul, norm_div, hn1, hn2]
  have hlt : t ^ k * (‖f.eval z₀‖ / ‖q.eval z₀‖) * ‖q.eval (z₀ + (t : ℂ) * ω) - q.eval z₀‖
      < t ^ k * (‖f.eval z₀‖ / ‖q.eval z₀‖) * (‖q.eval z₀‖ / 2) :=
    mul_lt_mul_of_pos_left hball (mul_pos htk (div_pos hf0n hq0n))
  have hsimp : t ^ k * (‖f.eval z₀‖ / ‖q.eval z₀‖) * (‖q.eval z₀‖ / 2)
      = t ^ k * ‖f.eval z₀‖ / 2 := by
    have hc' : ‖f.eval z₀‖ / ‖q.eval z₀‖ * ‖q.eval z₀‖ = ‖f.eval z₀‖ :=
      div_mul_cancel₀ _ hq0n.ne'
    calc t ^ k * (‖f.eval z₀‖ / ‖q.eval z₀‖) * (‖q.eval z₀‖ / 2)
        = t ^ k * (‖f.eval z₀‖ / ‖q.eval z₀‖ * ‖q.eval z₀‖) / 2 := by ring
      _ = t ^ k * ‖f.eval z₀‖ / 2 := by rw [hc']
  -- |f(z₀ + tω)| ≤ |f(z₀)|(1 − t^k) + (часть < t^k|f(z₀)|/2) < |f(z₀)|
  have hfin : ‖f.eval (z₀ + (t : ℂ) * ω)‖ < ‖f.eval z₀‖ := by
    rw [hsimp] at hlt
    nlinarith [mul_pos htk hf0n, key, hlt]
  exact absurd (hz₀ (z₀ + (t : ℂ) * ω)) (not_le.mpr hfin)

end Tensor.Cells.FTA.A4
