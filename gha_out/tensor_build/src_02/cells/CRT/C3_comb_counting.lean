import Tensor

/-! TENSOR
row: CRT
plan: C3
domain: comb
ns: Tensor.Cells.CRT.C3
thm: Tensor.Cells.CRT.C3.cell
idea: подсчёт: отображение k ↦ (k mod m, k mod n) из {0, …, mn − 1} в ZMod m × ZMod n инъективно (разность кратна m и n, значит и mn), а мощности обоих множеств равны mn; инъекция между равномощными конечными множествами — биекция, поэтому пара (a, b) имеет прообраз
source: доказательство подсчётом [по памяти]
expect: accept
-/

namespace Tensor.Cells.CRT.C3

/-- Пара остатков числа `k < m n` по модулям `m` и `n`. -/
def residues (m n : ℕ) (k : Fin (m * n)) : ZMod m × ZMod n := (((k : ℕ) : ZMod m), ((k : ℕ) : ZMod n))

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
  haveI : NeZero m := ⟨hm.ne'⟩
  haveI : NeZero n := ⟨hn.ne'⟩
  -- инъективность: i ≡ j по m и по n ⇒ по mn ⇒ i = j (оба меньше mn)
  have hinj : Function.Injective (residues m n) := by
    intro i j hij
    have h1 : ((i : ℕ) : ZMod m) = ((j : ℕ) : ZMod m) := congrArg Prod.fst hij
    have h2 : ((i : ℕ) : ZMod n) = ((j : ℕ) : ZMod n) := congrArg Prod.snd hij
    rw [ZMod.natCast_eq_natCast_iff] at h1 h2
    have h3 : (i : ℕ) ≡ j [MOD m * n] := (Nat.modEq_and_modEq_iff_modEq_mul hmn).mp ⟨h1, h2⟩
    apply Fin.ext
    unfold Nat.ModEq at h3
    rwa [Nat.mod_eq_of_lt i.isLt, Nat.mod_eq_of_lt j.isLt] at h3
  -- мощности равны: |Fin (mn)| = mn = |ZMod m × ZMod n|
  have hcard : Fintype.card (Fin (m * n)) = Fintype.card (ZMod m × ZMod n) := by
    rw [Fintype.card_fin, Fintype.card_prod, ZMod.card, ZMod.card]
  have hbij : Function.Bijective (residues m n) :=
    (Fintype.bijective_iff_injective_and_card (residues m n)).mpr ⟨hinj, hcard⟩
  obtain ⟨k, hk⟩ := hbij.2 ((a : ZMod m), (b : ZMod n))
  refine ⟨(k : ℕ), ?_, ?_⟩
  · have h1 : ((k : ℕ) : ZMod m) = (a : ZMod m) := congrArg Prod.fst hk
    exact (ZMod.natCast_eq_natCast_iff _ _ _).mp h1
  · have h2 : ((k : ℕ) : ZMod n) = (b : ZMod n) := congrArg Prod.snd hk
    exact (ZMod.natCast_eq_natCast_iff _ _ _).mp h2

end Tensor.Cells.CRT.C3
