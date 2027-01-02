import Tensor

/-! TENSOR
row: Vandermonde
plan: V2
domain: comb
ns: Tensor.Cells.Vandermonde.V2
thm: Tensor.Cells.Vandermonde.V2.cell
idea: индукция по m через правило Паскаля C(N + 1, k + 1) = C(N, k) + C(N, k + 1): обе стороны для m + 1 раскладываются на сумму тех же двух сумм для m (по антидиагоналям k и k + 1), а при m = 0 в сумме остаётся одно слагаемое C(n, k)
source: индукция [по памяти]
expect: accept
-/

namespace Tensor.Cells.Vandermonde.V2

theorem cell : Tensor.Rows.Vandermonde := by
  intro m n k
  induction m generalizing k with
  | zero =>
    cases k with
    | zero => simp [Finset.Nat.antidiagonal_zero]
    | succ k =>
      rw [Finset.Nat.sum_antidiagonal_succ]
      simp
  | succ m ih =>
    cases k with
    | zero => simp [Finset.Nat.antidiagonal_zero]
    | succ k =>
      rw [show m + 1 + n = (m + n) + 1 by omega, Nat.choose_succ_succ', ih k, ih (k + 1),
        Finset.Nat.sum_antidiagonal_succ, Finset.Nat.sum_antidiagonal_succ]
      simp only [Nat.choose_succ_succ', add_mul, Finset.sum_add_distrib, Nat.choose_zero_right]
      ring

end Tensor.Cells.Vandermonde.V2
