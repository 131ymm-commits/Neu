import Tensor

/-! TENSOR
row: InfPrimes
domain: topology
ns: Tensor.Probe.C3
thm: Tensor.Probe.C3.cell
expect: domain_missing
role: мутант: Евклид и неиспользуемый have с топологией; топология не должна найтись
-/

namespace Tensor.Probe.C3

theorem cell : Tensor.Rows.InfPrimes := by
  have _deco : IsOpen (Set.univ : Set ℤ) := isOpen_univ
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

end Tensor.Probe.C3
