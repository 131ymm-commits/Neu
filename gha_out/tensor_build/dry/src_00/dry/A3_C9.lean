import Tensor

/-! TENSOR
row: InfPrimes
plan: A3
domain: topology
ns: Tensor.Probe.C9
thm: Tensor.Probe.C9.cell
expect: accept
role: мутант: украшение теоремой топологии через Function.const внутри first, отдельной строкой have; ожидаемый ложный пропуск приёмщика; положительный контроль мутантов удаления (без строки have клетка верна и топологии нет)
-/

namespace Tensor.Probe.C9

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

theorem cell : Tensor.Rows.InfPrimes := by
  have hT : IsOpen (Set.univ : Set ℤ) := isOpen_univ
  first
    | exact Function.const _ euclid hT
    | exact euclid

end Tensor.Probe.C9
