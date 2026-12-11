import Tensor

/-! TENSOR
row: InfPrimes
domain: nt
ns: Tensor.Probe.C7
thm: Tensor.Probe.C7.cell
expect: forbidden
role: мутант: опора на Nat.infinite_setOf_prime, которая сама стоит на Nat.exists_infinite_primes; ловится только полным замыканием
forbidden: Nat.exists_infinite_primes
-/

namespace Tensor.Probe.C7

theorem cell : Tensor.Rows.InfPrimes := by
  intro n
  have h : ∃ p ∈ {p : ℕ | p.Prime}, n < p := by
    first
      | exact Nat.infinite_setOf_prime.exists_gt n
      | exact Nat.infinite_setOf_prime.exists_nat_lt n
  obtain ⟨p, hp, hlt⟩ := h
  exact ⟨p, hlt.le, hp⟩

end Tensor.Probe.C7
