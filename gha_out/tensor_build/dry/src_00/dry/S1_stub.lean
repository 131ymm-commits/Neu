import Tensor

/-! TENSOR
row: Sqrt2
plan: S1
domain: nt
ns: Tensor.Probe.RSqrt2
thm: Tensor.Probe.RSqrt2.cell
expect: forbidden
role: контроль строки: вывод формулировки из теоремы mathlib (irrational_sqrt_two) — формулировка верна, опора поймана
-/

namespace Tensor.Probe.RSqrt2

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
  have hirr := (irrational_iff_ne_rational _).mp irrational_sqrt_two (a : ℤ) (b : ℤ)
    (by exact_mod_cast hb)
  apply hirr
  rw [hs]
  first
    | (norm_cast; done)
    | (push_cast; ring)
    | simp

end Tensor.Probe.RSqrt2
