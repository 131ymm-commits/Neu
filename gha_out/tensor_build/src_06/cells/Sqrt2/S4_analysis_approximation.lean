import Tensor

/-! TENSOR
row: Sqrt2
plan: S4
domain: analysis
ns: Tensor.Cells.Sqrt2.S4
thm: Tensor.Cells.Sqrt2.S4.cell
idea: приближения: при a² = 2b², b > 0 число x = a/b − 1 лежит в (0, 1); числа b·xⁿ — целые вида p·b + q·a, положительные и стремятся к нулю (предел степеней числа из (0, 1)); целого числа между 0 и 1 нет
source: доказательство через ℤ[√2] [по памяти]
expect: accept
-/

namespace Tensor.Cells.Sqrt2.S4

theorem cell : Tensor.Rows.Sqrt2 := by
  intro a b hab
  by_contra hb
  have hbpos : (0 : ℝ) < b := by exact_mod_cast Nat.pos_of_ne_zero hb
  have hbne : (b : ℝ) ≠ 0 := ne_of_gt hbpos
  have ha0 : (0 : ℝ) ≤ a := Nat.cast_nonneg a
  have habR : (a : ℝ) ^ 2 = 2 * (b : ℝ) ^ 2 := by exact_mod_cast hab
  -- b < a < 2b
  have hlt1 : (b : ℝ) < a := by nlinarith [mul_pos hbpos hbpos]
  have hlt2 : (a : ℝ) < 2 * b := by nlinarith [mul_pos hbpos hbpos]
  -- x = a/b − 1: x·b = a − b и x·a = 2b − a
  obtain ⟨x, hxb⟩ : ∃ x : ℝ, x * b = a - b := ⟨(a - b) / b, div_mul_cancel₀ _ hbne⟩
  have hxa : x * a = 2 * b - a := by
    apply mul_left_cancel₀ hbne
    linear_combination (a : ℝ) * hxb + habR
  have hx0 : 0 < x := by nlinarith
  have hx1 : x < 1 := by nlinarith
  -- b·xⁿ = p·b + q·a с целыми p, q
  have hint : ∀ n : ℕ, ∃ p q : ℤ, (b : ℝ) * x ^ n = p * b + q * a := by
    intro n
    induction n with
    | zero => exact ⟨1, 0, by simp⟩
    | succ n ih =>
      obtain ⟨p, q, hpq⟩ := ih
      refine ⟨2 * q - p, p - q, ?_⟩
      push_cast
      linear_combination x * hpq + (p : ℝ) * hxb + (q : ℝ) * hxa
  -- b·xⁿ → 0: предел степеней числа из (0, 1)
  have hlim : Filter.Tendsto (fun n : ℕ => (b : ℝ) * x ^ n) Filter.atTop (nhds 0) := by
    have h := (tendsto_pow_atTop_nhds_zero_of_lt_one hx0.le hx1).const_mul (b : ℝ)
    rwa [mul_zero] at h
  -- значит, при некотором N число b·x^N меньше 1
  have hev : ∀ᶠ n in Filter.atTop, (b : ℝ) * x ^ n < 1 := by
    first
      | exact hlim.eventually (gt_mem_nhds one_pos)
      | exact hlim (Iio_mem_nhds one_pos)
  obtain ⟨N, hN⟩ := hev.exists
  obtain ⟨p, q, hpq⟩ := hint N
  have hposN : (0 : ℝ) < b * x ^ N := mul_pos hbpos (pow_pos hx0 N)
  -- целое p·b + q·a строго между 0 и 1
  have h0 : (0 : ℤ) < p * b + q * a := by
    have h : (0 : ℝ) < ((p * b + q * a : ℤ) : ℝ) := by push_cast; linarith
    exact_mod_cast h
  have h1 : p * b + q * a < (1 : ℤ) := by
    have h : ((p * b + q * a : ℤ) : ℝ) < 1 := by push_cast; linarith
    exact_mod_cast h
  omega

end Tensor.Cells.Sqrt2.S4
