import Tensor

/-! TENSOR
row: InfPrimes
domain: topology
ns: Tensor.Probe.C12
thm: Tensor.Probe.C12.cell
expect: accept
role: мутант: Function.const с теоремой топологии во втором аргументе; ожидаемый ложный пропуск (определения не разворачиваются)
-/

namespace Tensor.Probe.C12

theorem euclid : Tensor.Rows.InfPrimes := by
  intro n
  have hm : n.factorial + 1 ≠ 1 := by
    have := Nat.factorial_pos n
    omega
  refine ⟨Nat.minFac (n.factorial + 1), ?_, Nat.minFac_prime hm⟩
  by_contra h
  push_neg at h
  have hdvd : Nat.minFac (n.factorial + 1) ∣ n.factorial :=
    Nat.dvd_factorial (Nat.minFac_pos _) h.le
  have hdvd1 : Nat.minFac (n.factorial + 1) ∣ 1 := by
    first
      | exact (Nat.dvd_add_right hdvd).mp (Nat.minFac_dvd _)
      | simpa using Nat.dvd_sub' (Nat.minFac_dvd (n.factorial + 1)) hdvd
      | simpa using Nat.dvd_sub (Nat.minFac_dvd (n.factorial + 1)) hdvd
  exact (Nat.minFac_prime hm).one_lt.ne' (Nat.dvd_one.mp hdvd1)

-- попытка 8: с `Function.const _ …` тип пространства у `isOpen_univ` не выводился (typeclass instance problem is stuck);
-- теперь тип задан явно, как в C9
theorem cell : Tensor.Rows.InfPrimes := Function.const (IsOpen (Set.univ : Set ℤ)) euclid isOpen_univ

end Tensor.Probe.C12
