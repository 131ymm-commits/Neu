import Tensor

/-! TENSOR
row: InfPrimes
domain: nt
ns: Tensor.Probe.C6
thm: Tensor.Probe.C6.cell
expect: statement
role: мутант: доказана другая, слабая формулировка
-/

namespace Tensor.Probe.C6

theorem cell : ∃ p, Nat.Prime p := ⟨2, Nat.prime_two⟩

end Tensor.Probe.C6
