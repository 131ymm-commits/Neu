import Tensor

/-! TENSOR
row: Vandermonde
plan: V1
domain: rings
ns: Tensor.Probe.RVandermonde
thm: Tensor.Probe.RVandermonde.cell
expect: forbidden
role: контроль строки: вывод формулировки из теоремы mathlib (Nat.add_choose_eq) — формулировка верна, опора поймана
-/

namespace Tensor.Probe.RVandermonde

theorem cell : Tensor.Rows.Vandermonde := fun m n k => Nat.add_choose_eq m n k

end Tensor.Probe.RVandermonde
