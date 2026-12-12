import Tensor

/-! TENSOR
row: Sqrt2
domain: nt
ns: Tensor.Probe.RSqrt2N
thm: Tensor.Probe.RSqrt2N.cell
expect: forbidden
role: контроль дополнения списка (попытка 8): иррациональность √2 тактикой norm_num — без имени запрещённой теоремы в исходнике; norm_num берёт леммы Mathlib.Meta.NormNum.irrational_sqrt_*, найденные поиском попытки 7
-/

namespace Tensor.Probe.RSqrt2N

theorem cell : Tensor.Rows.Sqrt2 := by
  intro a b h
  by_contra hb
  have hb' : (b : ℝ) ≠ 0 := by exact_mod_cast hb
  have hsq : ((a : ℝ) / b) ^ 2 = 2 := by
    rw [div_pow, div_eq_iff (pow_ne_zero 2 hb')]
    exact_mod_cast h
  have hnn : (0 : ℝ) ≤ (a : ℝ) / b := by positivity
  have hs : Real.sqrt 2 = (a : ℝ) / b := by
    rw [← hsq, Real.sqrt_sq hnn]
  have h2 : Irrational (Real.sqrt 2) := by norm_num
  have hirr := (irrational_iff_ne_rational _).mp h2 (a : ℤ) (b : ℤ)
    (by exact_mod_cast hb)
  apply hirr
  rw [hs]
  first
    | (norm_cast; done)
    | (push_cast; ring)
    | simp

end Tensor.Probe.RSqrt2N
