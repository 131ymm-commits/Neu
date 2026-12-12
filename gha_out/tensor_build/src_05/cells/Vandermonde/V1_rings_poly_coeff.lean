import Tensor

/-! TENSOR
row: Vandermonde
plan: V1
domain: rings
ns: Tensor.Cells.Vandermonde.V1
thm: Tensor.Cells.Vandermonde.V1.cell
idea: производящий многочлен: (X + 1)^(m+n) = (X + 1)^m · (X + 1)^n в ℕ[X]; коэффициент при X^k слева — C(m + n, k), справа по правилу умножения многочленов — сумма C(m, i)·C(n, j) по i + j = k
source: маршрут mathlib (Nat.add_choose_eq) [по памяти]
expect: accept
-/

namespace Tensor.Cells.Vandermonde.V1

open Polynomial

theorem cell : Tensor.Rows.Vandermonde := by
  intro m n k
  have h := congrArg (fun p : ℕ[X] => p.coeff k) (pow_add (X + 1 : ℕ[X]) m n)
  simp only [Polynomial.coeff_mul, Polynomial.coeff_X_add_one_pow, Nat.cast_id] at h
  first
    | exact h
    | simpa using h

end Tensor.Cells.Vandermonde.V1
