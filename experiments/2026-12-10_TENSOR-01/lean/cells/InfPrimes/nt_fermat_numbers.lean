import Tensor

/-! TENSOR
row: InfPrimes
domain: nt
ns: Tensor.Cells.InfPrimes.NtFermat
thm: Tensor.Cells.InfPrimes.NtFermat.cell
idea: числа Ферма попарно взаимно просты; у n + 1 из них n + 1 разных простых делителей (принцип Дирихле)
source: Гольдбах, письмо Эйлеру, 1730 [по памяти]; Aigner, Ziegler, «Proofs from THE BOOK», гл. 1 [по памяти]
expect: accept
-/

namespace Tensor.Cells.InfPrimes.NtFermat

theorem cell : Tensor.Rows.InfPrimes := by
  intro n
  by_contra hcon
  push_neg at hcon
  have hne : ∀ k, Nat.fermatNumber k ≠ 1 := fun k => by
    have := Nat.three_le_fermatNumber k
    omega
  -- если все простые меньше n, то и наименьшие простые делители чисел Ферма меньше n
  have hlt : ∀ k, Nat.minFac (Nat.fermatNumber k) < n := fun k => by
    by_contra h
    push_neg at h
    exact hcon _ h (Nat.minFac_prime (hne k))
  have hcop : ∀ i j : ℕ, i ≠ j → Nat.Coprime (Nat.fermatNumber i) (Nat.fermatNumber j) := by
    intro i j hij
    first
      | exact Nat.coprime_fermatNumber_fermatNumber hij
      | exact (Nat.coprime_fermatNumber_fermatNumber hij).symm
      | exact Nat.coprime_fermatNumber_fermatNumber hij.symm
      | exact (Nat.coprime_fermatNumber_fermatNumber hij.symm).symm
  -- наименьшие простые делители разных чисел Ферма различны
  have hinj : Function.Injective
      (fun k : Fin (n + 1) => (⟨Nat.minFac (Nat.fermatNumber k), hlt k⟩ : Fin n)) := by
    intro i j hij
    have hval : Nat.minFac (Nat.fermatNumber i) = Nat.minFac (Nat.fermatNumber j) :=
      congrArg Fin.val hij
    by_contra hij'
    have hne' : (i : ℕ) ≠ j := fun h => hij' (Fin.ext h)
    have hd1 : Nat.minFac (Nat.fermatNumber i) ∣ Nat.fermatNumber i := Nat.minFac_dvd _
    have hd2 : Nat.minFac (Nat.fermatNumber i) ∣ Nat.fermatNumber j := by
      rw [hval]; exact Nat.minFac_dvd _
    have h1 : Nat.minFac (Nat.fermatNumber i) ∣ 1 := by
      have hg := Nat.dvd_gcd hd1 hd2
      first
        | rwa [Nat.Coprime.gcd_eq_one (hcop i j hne')] at hg
        | (rw [show Nat.gcd (Nat.fermatNumber i) (Nat.fermatNumber j) = 1 from hcop i j hne'] at hg; exact hg)
    exact (Nat.minFac_prime (hne i)).one_lt.ne' (Nat.dvd_one.mp h1)
  -- принцип Дирихле: n + 1 элементов не уложить в n без совпадений
  have hcard : n + 1 ≤ n := by
    first
      | (have h := Fintype.card_le_of_injective _ hinj; simp only [Fintype.card_fin] at h; exact h)
      | (have h := Fintype.card_le_of_injective _ hinj; simpa using h)
  omega

end Tensor.Cells.InfPrimes.NtFermat
