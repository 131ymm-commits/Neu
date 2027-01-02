import Tensor

/-! TENSOR
row: CRT
plan: C2
domain: nt
ns: Tensor.Cells.CRT.C2
thm: Tensor.Cells.CRT.C2.cell
idea: явная формула x = a·n^φ(m) + b·m^φ(n): по теореме Эйлера n^φ(m) ≡ 1 (mod m), а m^φ(n) делится на m (φ(n) ≥ 1); симметрично по модулю n
source: через теорему Эйлера [по памяти]
expect: accept
-/

namespace Tensor.Cells.CRT.C2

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
  refine ⟨a * n ^ Nat.totient m + b * m ^ Nat.totient n, ?_, ?_⟩
  · -- по модулю m
    have h1 : n ^ Nat.totient m ≡ 1 [MOD m] := Nat.ModEq.pow_totient hmn.symm
    have hφ : Nat.totient n ≠ 0 := (Nat.totient_pos.mpr hn).ne'
    have h2 : m ^ Nat.totient n ≡ 0 [MOD m] := Nat.modEq_zero_iff_dvd.mpr (dvd_pow_self m hφ)
    calc a * n ^ Nat.totient m + b * m ^ Nat.totient n ≡ a * 1 + b * 0 [MOD m] :=
          (h1.mul_left a).add (h2.mul_left b)
      _ = a := by ring
  · -- по модулю n
    have h1 : m ^ Nat.totient n ≡ 1 [MOD n] := Nat.ModEq.pow_totient hmn
    have hφ : Nat.totient m ≠ 0 := (Nat.totient_pos.mpr hm).ne'
    have h2 : n ^ Nat.totient m ≡ 0 [MOD n] := Nat.modEq_zero_iff_dvd.mpr (dvd_pow_self n hφ)
    calc a * n ^ Nat.totient m + b * m ^ Nat.totient n ≡ a * 0 + b * 1 [MOD n] :=
          (h2.mul_left a).add (h1.mul_left b)
      _ = b := by ring

end Tensor.Cells.CRT.C2
