import Tensor

/-! TENSOR
row: InfPrimes
domain: nt
ns: Tensor.Probe.C5
thm: Tensor.Probe.C5.cell
expect: compile
role: мутант: доказательство не проходит проверку типов
-/

namespace Tensor.Probe.C5

theorem cell : Tensor.Rows.InfPrimes := by
  exact Nat.prime_two

end Tensor.Probe.C5
