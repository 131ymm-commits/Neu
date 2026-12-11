import Tensor

/-! TENSOR
row: FermatLittle
plan: F4
domain: groups
ns: Tensor.Cells.FermatLittle.F4
thm: Tensor.Cells.FermatLittle.F4.cell
idea: ожерелья: группа ℤ/p циклических сдвигов действует на aᵖ словах длины p; это p-группа, поэтому число слов сравнимо по модулю p с числом неподвижных слов, а неподвижны ровно a постоянных слов
source: Голомб (1956), ожерелья [по памяти]
expect: accept
-/

namespace Tensor.Cells.FermatLittle.F4

/-- Циклический сдвиг слов длины `p` над алфавитом `Fin a`: элемент `g` группы
`Multiplicative (ZMod p)` переводит слово `f` в `i ↦ f (i + g)`. -/
instance shift {p a : ℕ} : MulAction (Multiplicative (ZMod p)) (ZMod p → Fin a) where
  smul g f := fun i => f (i + Multiplicative.toAdd g)
  one_smul f := by
    funext i
    show f (i + Multiplicative.toAdd 1) = f i
    rw [toAdd_one, add_zero]
  mul_smul g h f := by
    funext i
    show f (i + Multiplicative.toAdd (g * h)) =
      f (i + Multiplicative.toAdd g + Multiplicative.toAdd h)
    rw [toAdd_mul, add_assoc]

/-- Слова, неподвижные при всех сдвигах, — постоянные: их столько же, сколько букв. -/
def fixEquiv (p a : ℕ) :
    MulAction.fixedPoints (Multiplicative (ZMod p)) (ZMod p → Fin a) ≃ Fin a where
  toFun f := f.1 0
  invFun c := ⟨fun _ => c, MulAction.mem_fixedPoints.mpr fun _ => rfl⟩
  left_inv f := by
    apply Subtype.ext
    funext i
    have h := congrFun (MulAction.mem_fixedPoints.mp f.2 (Multiplicative.ofAdd i)) 0
    change f.1 (0 + Multiplicative.toAdd (Multiplicative.ofAdd i)) = f.1 0 at h
    rw [toAdd_ofAdd, zero_add] at h
    exact h.symm
  right_inv _ := rfl

theorem cell : Tensor.Rows.FermatLittle := by
  intro p a hp
  haveI := Fact.mk hp
  -- группа сдвигов — p-группа: её порядок p
  have hG : IsPGroup p (Multiplicative (ZMod p)) := by
    apply IsPGroup.of_card (n := 1)
    first
      | (rw [pow_one, Nat.card_eq_fintype_card, Fintype.card_multiplicative, ZMod.card])
      | (rw [pow_one, Nat.card_congr Multiplicative.toAdd, Nat.card_zmod])
  -- число слов сравнимо с числом неподвижных слов по модулю p
  have key := hG.card_modEq_card_fixedPoints (ZMod p → Fin a)
  rw [Nat.card_congr (fixEquiv p a), Nat.card_fun, Nat.card_zmod] at key
  simpa using key

end Tensor.Cells.FermatLittle.F4
