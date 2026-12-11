import Tensor

/-! TENSOR
row: CRT
plan: C1
domain: nt
ns: Tensor.Cells.CRT.C1
thm: Tensor.Cells.CRT.C1.cell
idea: соотношение Безу из расширенного алгоритма Евклида: gcdA·m + gcdB·n = gcd(m, n) = 1; тогда z = a·(gcdB·n) + b·(gcdA·m) сравнимо с a по модулю m и с b по модулю n; ответ — неотрицательный остаток z по модулю m·n
source: Цинь Цзюшао; Гаусс [по памяти]; маршрут mathlib (Nat.chineseRemainder через Nat.xgcd)
expect: accept
-/

namespace Tensor.Cells.CRT.C1

/-- Из целых `u, v` с `u·m + v·n = 1` — натуральное решение: неотрицательный остаток
`z = a·(v n) + b·(u m)` по модулю `m n`. -/
theorem of_bezout (m n a b : ℕ) (hm : 0 < m) (hn : 0 < n) (u v : ℤ)
    (h : u * m + v * n = 1) : ∃ x, x ≡ a [MOD m] ∧ x ≡ b [MOD n] := by
  obtain ⟨z, hz⟩ : ∃ z : ℤ, z = a * (v * n) + b * (u * m) := ⟨_, rfl⟩
  have hpos : (0 : ℤ) < (m : ℤ) * n := by
    have hm' : (0 : ℤ) < m := by exact_mod_cast hm
    have hn' : (0 : ℤ) < n := by exact_mod_cast hn
    exact mul_pos hm' hn'
  have hN : ((m : ℤ) * n) ≠ 0 := hpos.ne'
  have hnn : 0 ≤ z % ((m : ℤ) * n) := Int.emod_nonneg z hN
  have hx : (((z % ((m : ℤ) * n)).toNat : ℕ) : ℤ) = z % ((m : ℤ) * n) := Int.toNat_of_nonneg hnn
  refine ⟨(z % ((m : ℤ) * n)).toNat, ?_, ?_⟩
  · -- по модулю m: z = a + m·(u(b − a))
    have hza : z = a + m * (u * (b - a)) := by
      rw [hz]
      linear_combination (a : ℤ) * h
    have key : (((z % ((m : ℤ) * n)).toNat : ℕ) : ℤ) % m = (a : ℤ) % m := by
      rw [hx, Int.emod_emod_of_dvd z (dvd_mul_right (m : ℤ) n), hza, Int.add_mul_emod_self_left]
    show (z % ((m : ℤ) * n)).toNat % m = a % m
    first
      | exact_mod_cast key
      | exact Nat.cast_injective (R := ℤ) (by push_cast; exact key)
  · -- по модулю n: z = b + n·(v(a − b))
    have hzb : z = b + n * (v * (a - b)) := by
      rw [hz]
      linear_combination (b : ℤ) * h
    have key : (((z % ((m : ℤ) * n)).toNat : ℕ) : ℤ) % n = (b : ℤ) % n := by
      rw [hx, Int.emod_emod_of_dvd z (dvd_mul_left (n : ℤ) m), hzb, Int.add_mul_emod_self_left]
    show (z % ((m : ℤ) * n)).toNat % n = b % n
    first
      | exact_mod_cast key
      | exact Nat.cast_injective (R := ℤ) (by push_cast; exact key)
theorem cell : Tensor.Rows.CRT := by
  intro m n a b hmn
  rcases Nat.eq_zero_or_pos m with hm | hm
  · subst hm
    have hn : n = 1 := (Nat.coprime_zero_left n).mp hmn
    subst hn
    exact ⟨a, Nat.ModEq.refl a, Nat.modEq_one⟩
  rcases Nat.eq_zero_or_pos n with hn | hn
  · subst hn
    have hm1 : m = 1 := (Nat.coprime_zero_right m).mp hmn
    subst hm1
    exact ⟨b, Nat.modEq_one, Nat.ModEq.refl b⟩
  -- Безу: (1 : ℤ) = m·gcdA + n·gcdB
  have hg := Nat.gcd_eq_gcd_ab m n
  rw [Nat.Coprime.gcd_eq_one hmn, Nat.cast_one] at hg
  exact of_bezout m n a b hm hn (Nat.gcdA m n) (Nat.gcdB m n) (by linear_combination -hg)

end Tensor.Cells.CRT.C1
