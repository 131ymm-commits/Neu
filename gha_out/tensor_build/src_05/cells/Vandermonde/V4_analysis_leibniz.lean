import Tensor

/-! TENSOR
row: Vandermonde
plan: V4
domain: analysis
ns: Tensor.Cells.Vandermonde.V4
thm: Tensor.Cells.Vandermonde.V4.cell
idea: k-я производная в нуле: (x + 1)^(m+n) = (x + 1)^m · (x + 1)^n; k-я производная (x + 1)^N в нуле — убывающий факториал N·(N−1)…(N−k+1) = k!·C(N, k); k-я производная произведения — по правилу Лейбница; после сокращения на k! — тождество
source: производящие функции [по памяти]; задуманная пара «переодевания» с V1
expect: accept
-/

namespace Tensor.Cells.Vandermonde.V4

open Finset

/-- k-я производная (x + 1)^N в нуле — убывающий факториал. -/
theorem iter_pow_zero (N k : ℕ) :
    iteratedDeriv k (fun x : ℝ => (x + 1) ^ N) 0 = (N.descFactorial k : ℝ) := by
  rw [iteratedDeriv_comp_add_const k (fun x : ℝ => x ^ N) 1]
  simp

theorem cell : Tensor.Rows.Vandermonde := by
  intro m n k
  -- k-я производная в нуле обеих частей (x + 1)^(m+n) = (x + 1)^m · (x + 1)^n
  have hL := iter_pow_zero (m + n) k
  have hprod : (fun x : ℝ => (x + 1) ^ (m + n)) = fun x => (x + 1) ^ m * (x + 1) ^ n := by
    funext x
    rw [pow_add]
  have hfm : ContDiffAt ℝ k (fun x : ℝ => (x + 1) ^ m) 0 := by
    first
      | exact ((contDiff_id.add contDiff_const).pow m).contDiffAt
      | fun_prop
  have hfn : ContDiffAt ℝ k (fun x : ℝ => (x + 1) ^ n) 0 := by
    first
      | exact ((contDiff_id.add contDiff_const).pow n).contDiffAt
      | fun_prop
  -- правило Лейбница
  rw [hprod, iteratedDeriv_fun_mul hfm hfn] at hL
  simp only [iter_pow_zero] at hL
  have hN : (m + n).descFactorial k =
      ∑ i ∈ range (k + 1), k.choose i * m.descFactorial i * n.descFactorial (k - i) := by
    exact_mod_cast hL.symm
  -- убывающий факториал = k!·C(·, k), и C(k, i)·i!·(k − i)! = k!
  have hterm : ∀ i ∈ range (k + 1),
      k.choose i * m.descFactorial i * n.descFactorial (k - i) =
        k.factorial * (m.choose i * n.choose (k - i)) := by
    intro i hi
    have hik : i ≤ k := by
      have := mem_range.mp hi
      omega
    rw [Nat.descFactorial_eq_factorial_mul_choose, Nat.descFactorial_eq_factorial_mul_choose,
      ← Nat.choose_mul_factorial_mul_factorial hik]
    ring
  rw [sum_congr rfl hterm, ← mul_sum, Nat.descFactorial_eq_factorial_mul_choose] at hN
  have hC := Nat.eq_of_mul_eq_mul_left (Nat.factorial_pos k) hN
  rw [hC, Finset.Nat.sum_antidiagonal_eq_sum_range_succ_mk]
  all_goals first | rfl | simp

end Tensor.Cells.Vandermonde.V4
