import Tensor

/-! TENSOR
row: Sqrt2
plan: S3
domain: rings
ns: Tensor.Cells.Sqrt2.S3
thm: Tensor.Cells.Sqrt2.S3.cell
idea: рациональные корни: a/b — корень унитарного многочлена X² − 2 над ℤ, значит по теореме о рациональных корнях a/b — целое n; но n² = 2 в целых невозможно
source: теорема о рациональных корнях [по памяти]
expect: accept
-/

namespace Tensor.Cells.Sqrt2.S3

theorem cell : Tensor.Rows.Sqrt2 := by
  intro a b hab
  by_contra hb
  have hbq : (b : ℚ) ≠ 0 := by exact_mod_cast hb
  have habq : (a : ℚ) ^ 2 = 2 * (b : ℚ) ^ 2 := by exact_mod_cast hab
  -- r = a/b — корень X² − 2
  have hr2 : ((a : ℚ) / b) ^ 2 = 2 := by
    rw [div_pow, habq]
    first
      | (rw [mul_div_assoc, div_self (pow_ne_zero 2 hbq), mul_one])
      | (field_simp; done)
  have hmon : (Polynomial.X ^ 2 - Polynomial.C (2 : ℤ)).Monic :=
    Polynomial.monic_X_pow_sub_C 2 (by norm_num)
  have hroot : Polynomial.aeval ((a : ℚ) / b) (Polynomial.X ^ 2 - Polynomial.C (2 : ℤ)) = 0 := by
    first
      | (rw [map_sub, map_pow, Polynomial.aeval_X, Polynomial.aeval_C, hr2]; simp)
      | (simp [hr2]; done)
      | (simp; rw [hr2]; norm_num)
  -- корень унитарного многочлена над ℤ из ℚ — целое число
  obtain ⟨n, hn, -⟩ := exists_integer_of_is_root_of_monic hmon hroot
  have hn2 : n ^ 2 = 2 := by
    have h := hr2
    rw [hn] at h
    have h' : ((n : ℚ)) ^ 2 = 2 := by simpa using h
    exact_mod_cast h'
  -- у X² − 2 нет целых корней
  have h1 : -2 < n := by nlinarith
  have h2 : n < 2 := by nlinarith
  interval_cases n <;> first | (norm_num at hn2) | omega | (simp at hn2)

end Tensor.Cells.Sqrt2.S3
