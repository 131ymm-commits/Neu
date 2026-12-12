import Tensor

/-! TENSOR
row: TwoSquares
plan: T1
domain: rings
ns: Tensor.Cells.TwoSquares.T1
thm: Tensor.Cells.TwoSquares.T1.cell
idea: гауссовы целые: если бы p ≡ 1 (mod 4) было неприводимо в ℤ[i], то, так как ℤ[i] — кольцо главных идеалов, идеал (p) был бы максимальным, значит простым, и p было бы простым элементом; но простое натуральное, простое в ℤ[i], сравнимо с 3 по модулю 4. Значит p = z·w без обратимых множителей; норма мультипликативна: N(z)·N(w) = p², N(z), N(w) ≠ 1, откуда N(z) = re(z)² + im(z)² = p
source: Дедекинд [по памяти]; маршрут mathlib (Nat.Prime.sq_add_sq)
expect: accept
-/

namespace Tensor.Cells.TwoSquares.T1

theorem cell : Tensor.Rows.TwoSquares := by
  intro p hp hp4
  haveI := Fact.mk hp
  -- p не прост в ℤ[i]: простое натуральное, простое в ℤ[i], даёт остаток 3 по модулю 4
  have hnprime : ¬ Prime (p : GaussianInt) := by
    intro hpr
    have h3 := GaussianInt.mod_four_eq_three_of_nat_prime_of_prime p hpr
    omega
  -- кольцо главных идеалов: неприводимый ⇒ (p) максимален ⇒ прост ⇒ p прост
  have hnirr : ¬ Irreducible (p : GaussianInt) := by
    intro hirr
    have hmax := PrincipalIdealRing.isMaximal_of_irreducible hirr
    have hp0 : (p : GaussianInt) ≠ 0 := hirr.ne_zero
    exact hnprime ((Ideal.span_singleton_prime hp0).mp hmax.isPrime)
  -- p — не единица: N(p) = p² ≠ 1
  have hpu : ¬ IsUnit (p : GaussianInt) := by
    intro hu
    have h1 := Zsqrtd.norm_eq_one_iff.mpr hu
    rw [Zsqrtd.norm_natCast, Int.natAbs_mul, mul_eq_one] at h1
    exact (ne_of_lt hp.one_lt).symm h1.1
  -- p = a·b без обратимых множителей
  have hab : ∃ a b, (p : GaussianInt) = a * b ∧ ¬IsUnit a ∧ ¬IsUnit b := by
    simpa [irreducible_iff, hpu, not_forall, not_or] using hnirr
  obtain ⟨a, b, hpab, hau, hbu⟩ := hab
  -- N(a)·N(b) = p², ни одна норма не равна 1, значит N(a) = p
  have hnap : (Zsqrtd.norm a).natAbs = p :=
    ((hp.mul_eq_prime_sq_iff (mt Zsqrtd.norm_eq_one_iff.1 hau)
        (mt Zsqrtd.norm_eq_one_iff.1 hbu)).1 <| by
      rw [← Int.natCast_inj, Int.natCast_pow, sq, ← @Zsqrtd.norm_natCast (-1), hpab]
      simp).1
  exact ⟨a.re.natAbs, a.im.natAbs, by simpa [GaussianInt.natAbs_norm_eq, sq] using hnap⟩

end Tensor.Cells.TwoSquares.T1
