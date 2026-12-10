import Tensor

/-! TENSOR
row: InfPrimes
domain: topology
ns: Tensor.Probe.C3b
thm: Tensor.Probe.C3b.cell
expect: domain_missing
role: мутант: украшение через And.intro и проекцию .2; после свёртки проекции конструктора (попытка 3) топология не должна найтись
-/

namespace Tensor.Probe.C3b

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

theorem cell : Tensor.Rows.InfPrimes :=
  (And.intro (isOpen_univ : IsOpen (Set.univ : Set ℤ)) euclid).2

end Tensor.Probe.C3b
