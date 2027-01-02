import Tensor

/-! TENSOR
row: InfPrimes
domain: nt
ns: Tensor.Probe.C1
thm: Tensor.Probe.C1.cell
expect: forbidden
role: контроль: прямая ссылка на теорему mathlib попадает в запрещённые опоры
-/

namespace Tensor.Probe.C1

theorem cell : Tensor.Rows.InfPrimes := Nat.exists_infinite_primes

end Tensor.Probe.C1
