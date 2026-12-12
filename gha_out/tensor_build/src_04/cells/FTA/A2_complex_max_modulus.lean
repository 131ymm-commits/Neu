import Tensor

/-! TENSOR
row: FTA
plan: A2
domain: complex
ns: Tensor.Cells.FTA.A2
thm: Tensor.Cells.FTA.A2.cell
idea: принцип максимума модуля: |f| достигает наименьшего значения в точке z₀ (f растёт на бесконечности); если у f нет корней, то 1/f — целая функция, и |1/f| достигает наибольшего значения в z₀ на связном открытом ℂ; по принципу максимума 1/f постоянна, значит f постоянна, что противоречит deg f > 0
source: через принцип максимума модуля [по памяти]
expect: accept
-/

namespace Tensor.Cells.FTA.A2

open Polynomial

theorem cell : Tensor.Rows.FTA := by
  intro f hf
  -- бесконечность ℂ — через характеристику 0: иначе поиск экземпляра `Infinite ℂ` идёт через
  -- алгебраическую замкнутость ℂ, то есть через саму основную теорему алгебры
  haveI : Infinite ℂ := CharZero.infinite ℂ
  by_contra! hf'
  -- точка минимума |f|
  obtain ⟨z₀, hz₀⟩ := f.exists_forall_norm_le
  -- g = 1/f — целая, |g| наибольшее в z₀
  have hd : DifferentiableOn ℂ (fun z => (f.eval z)⁻¹) Set.univ :=
    (f.differentiable.inv hf').differentiableOn
  have hmax : IsMaxOn (norm ∘ fun z => (f.eval z)⁻¹) Set.univ z₀ := by
    rw [isMaxOn_iff]
    intro z _
    simp only [Function.comp_apply, norm_inv]
    exact inv_anti₀ (norm_pos_iff.mpr (hf' z₀)) (hz₀ z)
  -- принцип максимума модуля: 1/f постоянна на ℂ
  have heq := Complex.eqOn_of_isPreconnected_of_isMaxOn_norm isPreconnected_univ isOpen_univ hd
    (Set.mem_univ z₀) hmax
  -- значит f = C (f z₀)
  have hconst : f = C (f.eval z₀) := by
    apply Polynomial.funext
    intro z
    have h := heq (Set.mem_univ z)
    simp only [Function.const_apply] at h
    rw [eval_C]
    exact inv_injective h
  rw [hconst] at hf
  rw [degree_C (hf' z₀)] at hf
  exact lt_irrefl _ hf

end Tensor.Cells.FTA.A2
