import Tensor

/-! TENSOR
row: InfPrimes
domain: topology
ns: Tensor.Probe.C11
thm: Tensor.Probe.C11.cell
expect: accept
role: мутант: match на паре (теорема топологии, доказательство); ожидаемый ложный пропуск (сопоставление с образцом на конструкторе не сворачивается)
-/

namespace Tensor.Probe.C11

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
  match (⟨isOpen_univ, euclid⟩ : IsOpen (Set.univ : Set ℤ) ∧ Tensor.Rows.InfPrimes) with
  | ⟨_, h⟩ => h

end Tensor.Probe.C11
