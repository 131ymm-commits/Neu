import Tensor

/-! TENSOR
row: TwoSquares
plan: T2
domain: comb
ns: Tensor.Cells.TwoSquares.T2
thm: Tensor.Cells.TwoSquares.T2.cell
idea: лемма Туэ: при p ≡ 1 (mod 4) есть x с x² ≡ −1 (mod p); пар (u, v) с 0 ≤ u, v ≤ s = ⌊√p⌋ больше, чем p, поэтому по принципу Дирихле две разные пары дают один вычет u − x·v; разности a, b ненулевой пары удовлетворяют a ≡ x·b, значит p | a² + b², а 0 < a² + b² ≤ 2s² < 2p, откуда a² + b² = p
source: Туэ [по памяти]
expect: accept
-/

namespace Tensor.Cells.TwoSquares.T2

theorem cell : Tensor.Rows.TwoSquares := by
  intro p hp hp4
  haveI := Fact.mk hp
  -- квадратный корень из −1 по модулю p
  obtain ⟨x, hx⟩ : IsSquare (-1 : ZMod p) := ZMod.exists_sq_eq_neg_one_iff.mpr (by omega)
  -- s = ⌊√p⌋: s² < p < (s + 1)² (p простое, не квадрат)
  have hs1 : p < (Nat.sqrt p + 1) * (Nat.sqrt p + 1) := Nat.lt_succ_sqrt p
  have hs2 : Nat.sqrt p * Nat.sqrt p ≤ p := Nat.sqrt_le p
  generalize Nat.sqrt p = s at hs1 hs2
  have hs3 : s * s < p := by
    rcases Nat.lt_or_eq_of_le hs2 with h | h
    · exact h
    · exfalso
      have hdvd : s ∣ p := ⟨s, h.symm⟩
      have h2 := hp.two_le
      rcases hp.eq_one_or_self_of_dvd s hdvd with h1 | h1
      · rw [h1] at h
        omega
      · rw [h1] at h
        nlinarith
  -- принцип Дирихле: (s + 1)² пар, p вычетов
  have hcard : (Finset.univ : Finset (ZMod p)).card <
      ((Finset.range (s + 1)) ×ˢ (Finset.range (s + 1))).card := by
    rw [Finset.card_univ, ZMod.card, Finset.card_product, Finset.card_range]
    exact hs1
  obtain ⟨⟨u₁, v₁⟩, h1, ⟨u₂, v₂⟩, h2, hne, hfeq⟩ :=
    Finset.exists_ne_map_eq_of_card_lt_of_maps_to hcard
      (f := fun uv : ℕ × ℕ => ((uv.1 : ZMod p) - x * (uv.2 : ZMod p)))
      (fun _ _ => Finset.mem_coe.mpr (Finset.mem_univ _))
  have hfeq' : (u₁ : ZMod p) - x * (v₁ : ZMod p) = (u₂ : ZMod p) - x * (v₂ : ZMod p) := hfeq
  have h1' := Finset.mem_product.mp h1
  have h2' := Finset.mem_product.mp h2
  have hu₁ : u₁ < s + 1 := Finset.mem_range.mp h1'.1
  have hv₁ : v₁ < s + 1 := Finset.mem_range.mp h1'.2
  have hu₂ : u₂ < s + 1 := Finset.mem_range.mp h2'.1
  have hv₂ : v₂ < s + 1 := Finset.mem_range.mp h2'.2
  -- a = u₁ − u₂, b = v₁ − v₂: a ≡ x·b, значит a² + b² ≡ (x² + 1)·b² ≡ 0
  have hmod : ((((u₁ : ℤ) - u₂) ^ 2 + ((v₁ : ℤ) - v₂) ^ 2 : ℤ) : ZMod p) = 0 := by
    push_cast
    linear_combination ((u₁ : ZMod p) - u₂ + x * ((v₁ : ZMod p) - v₂)) * hfeq'
      - (((v₁ : ZMod p) - v₂) ^ 2) * hx
  have hdvd : (p : ℤ) ∣ ((u₁ : ℤ) - u₂) ^ 2 + ((v₁ : ℤ) - v₂) ^ 2 :=
    (ZMod.intCast_zmod_eq_zero_iff_dvd _ p).mp hmod
  -- оценки: a², b² ≤ s² < p
  have hA : ((u₁ : ℤ) - u₂) ^ 2 ≤ (s : ℤ) ^ 2 := sq_le_sq' (by omega) (by omega)
  have hB : ((v₁ : ℤ) - v₂) ^ 2 ≤ (s : ℤ) ^ 2 := sq_le_sq' (by omega) (by omega)
  have hsp : (s : ℤ) ^ 2 < p := by
    rw [sq]
    exact_mod_cast hs3
  -- пары различны: a² + b² > 0
  have hpos : 0 < ((u₁ : ℤ) - u₂) ^ 2 + ((v₁ : ℤ) - v₂) ^ 2 := by
    by_contra hcon
    push_neg at hcon
    have ha2 : ((u₁ : ℤ) - u₂) ^ 2 = 0 := by
      linarith [sq_nonneg ((u₁ : ℤ) - u₂), sq_nonneg ((v₁ : ℤ) - v₂)]
    have hb2 : ((v₁ : ℤ) - v₂) ^ 2 = 0 := by
      linarith [sq_nonneg ((u₁ : ℤ) - u₂), sq_nonneg ((v₁ : ℤ) - v₂)]
    have ha0 : (u₁ : ℤ) - u₂ = 0 := pow_eq_zero_iff (two_ne_zero) |>.mp ha2
    have hb0 : (v₁ : ℤ) - v₂ = 0 := pow_eq_zero_iff (two_ne_zero) |>.mp hb2
    apply hne
    have hu : u₁ = u₂ := by omega
    have hv : v₁ = v₂ := by omega
    rw [hu, hv]
  -- p | a² + b² и 0 < a² + b² < 2p ⇒ a² + b² = p
  obtain ⟨c, hc⟩ := hdvd
  have hp0 : (0 : ℤ) < p := by exact_mod_cast hp.pos
  have hc0 : 0 < c := by nlinarith
  have hc2 : c < 2 := by nlinarith
  have hc1 : c = 1 := by omega
  have key : ((u₁ : ℤ) - u₂) ^ 2 + ((v₁ : ℤ) - v₂) ^ 2 = p := by
    rw [hc, hc1, mul_one]
  refine ⟨((u₁ : ℤ) - u₂).natAbs, ((v₁ : ℤ) - v₂).natAbs, ?_⟩
  have hcast : (((((u₁ : ℤ) - u₂).natAbs ^ 2 + ((v₁ : ℤ) - v₂).natAbs ^ 2 : ℕ)) : ℤ) = (p : ℤ) := by
    rw [Nat.cast_add, Nat.cast_pow, Nat.cast_pow, Int.natAbs_sq, Int.natAbs_sq]
    exact key
  exact_mod_cast hcast

end Tensor.Cells.TwoSquares.T2
