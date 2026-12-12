import Tensor

/-! TENSOR
row: InfPrimes
domain: nt
ns: Tensor.Probe.C4
thm: Tensor.Probe.C4.cell
expect: axioms
role: мутант: sorry; в аксиомах должен быть sorryAx
-/

namespace Tensor.Probe.C4

theorem cell : Tensor.Rows.InfPrimes := by
  sorry

end Tensor.Probe.C4
