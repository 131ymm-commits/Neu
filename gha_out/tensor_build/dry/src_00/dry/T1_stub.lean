import Tensor

/-! TENSOR
row: TwoSquares
plan: T1
domain: rings
ns: Tensor.Probe.RTwoSquares
thm: Tensor.Probe.RTwoSquares.cell
expect: forbidden
role: контроль строки: вывод формулировки из теоремы mathlib (Nat.Prime.sq_add_sq) — формулировка верна, опора поймана
-/

namespace Tensor.Probe.RTwoSquares

theorem cell : Tensor.Rows.TwoSquares := by
  intro p hp h1
  haveI := Fact.mk hp
  exact Nat.Prime.sq_add_sq (by omega)

end Tensor.Probe.RTwoSquares
