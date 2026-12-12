import Tensor

/-! TENSOR
row: Sqrt2
plan: S1
domain: nt
ns: Tensor.Cells.Sqrt2.S1
thm: Tensor.Cells.Sqrt2.S1.cell
idea: чётность и спуск: 2 ∣ a², а двойка простая, значит 2 ∣ a; тогда b² = 2c², и так же 2 ∣ b; решение (c, b/2) меньше — сильная индукция по b
source: классическое (Евклид, «Начала», кн. X) [по памяти]
expect: accept
-/

namespace Tensor.Cells.Sqrt2.S1

theorem cell : Tensor.Rows.Sqrt2 := by
  intro a b
  induction b using Nat.strong_induction_on generalizing a with
  | ind b ih =>
    intro hab
    -- 2 ∣ a², а двойка простая, значит 2 ∣ a
    have h2a2 : 2 ∣ a ^ 2 := ⟨b ^ 2, hab⟩
    have h2a : 2 ∣ a := Nat.Prime.dvd_of_dvd_pow Nat.prime_two h2a2
    obtain ⟨c, rfl⟩ := h2a
    have hb2 : b ^ 2 = 2 * c ^ 2 := by
      first
        | linarith
        | (ring_nf at hab ⊢; omega)
    -- так же 2 ∣ b
    have h2b2 : 2 ∣ b ^ 2 := ⟨c ^ 2, hb2⟩
    have h2b : 2 ∣ b := Nat.Prime.dvd_of_dvd_pow Nat.prime_two h2b2
    obtain ⟨d, rfl⟩ := h2b
    have hcd : c ^ 2 = 2 * d ^ 2 := by
      first
        | linarith
        | (ring_nf at hb2 ⊢; omega)
    -- (c, d) — решение с d < 2d: по предположению индукции d = 0
    rcases Nat.eq_zero_or_pos d with hd | hd
    · omega
    · have h := ih d (by omega) c hcd
      omega

end Tensor.Cells.Sqrt2.S1
