import Tensor

/-! TENSOR
row: FTA
plan: A1
domain: complex
ns: Tensor.Cells.FTA.A1
thm: Tensor.Cells.FTA.A1.cell
idea: Лиувилль: если у f нет корней, то 1/f — целая функция; |f(z)| → ∞ при |z| → ∞, значит 1/f → 0 на бесконечности, и по теореме Лиувилля 1/f ≡ 0; тогда f совпадает с постоянной C 0 во всех точках, что противоречит deg f > 0
source: Лиувилль [по памяти]; маршрут mathlib (Complex.exists_root)
expect: accept
-/

namespace Tensor.Cells.FTA.A1

open Polynomial Bornology Complex

theorem cell : Tensor.Rows.FTA := by
  intro f hf
  -- бесконечность ℂ — через характеристику 0: иначе поиск экземпляра `Infinite ℂ` идёт через
  -- алгебраическую замкнутость ℂ, то есть через саму основную теорему алгебры
  haveI : Infinite ℂ := CharZero.infinite ℂ
  by_contra! hf'
  -- 1/f — целая и стремится к нулю на бесконечности; по Лиувиллю 1/f ≡ 0
  have (z : ℂ) : (f.eval z)⁻¹ = 0 :=
    (f.differentiable.inv hf').apply_eq_of_tendsto_cocompact z <|
      Metric.cobounded_eq_cocompact (α := ℂ) ▸ (Filter.tendsto_inv₀_cobounded.comp <| by
        simpa only [tendsto_norm_atTop_iff_cobounded]
          using f.tendsto_norm_atTop hf tendsto_norm_cobounded_atTop)
  -- значит f = C 0, а у неё нет положительной степени
  obtain rfl : f = C 0 := Polynomial.funext fun z ↦ inv_injective <| by simp [this]
  simp at hf

end Tensor.Cells.FTA.A1
