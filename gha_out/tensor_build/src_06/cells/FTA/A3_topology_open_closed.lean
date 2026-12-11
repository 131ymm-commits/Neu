import Tensor

/-! TENSOR
row: FTA
plan: A3
domain: topology
ns: Tensor.Cells.FTA.A3
thm: Tensor.Cells.FTA.A3.cell
idea: открыто и замкнуто: непостоянная f по теореме об открытом отображении переводит ℂ в открытое множество; отображение многочлена замкнуто (оно собственное: |f(z)| → ∞), поэтому образ ℂ замкнут; непустое открыто-замкнутое подмножество связного ℂ — всё ℂ, значит 0 лежит в образе
source: через открытость и собственность [по памяти]
expect: accept
-/

namespace Tensor.Cells.FTA.A3

open Polynomial

theorem cell : Tensor.Rows.FTA := by
  intro f hf
  -- бесконечность ℂ — через характеристику 0: иначе поиск экземпляра `Infinite ℂ` идёт через
  -- алгебраическую замкнутость ℂ, то есть через саму основную теорему алгебры
  haveI : Infinite ℂ := CharZero.infinite ℂ
  -- f аналитична на ℂ
  have han : AnalyticOnNhd ℂ (fun z => f.eval z) Set.univ :=
    fun z _ => f.differentiable.analyticAt z
  rcases han.is_constant_or_isOpenMap with ⟨w, hw⟩ | hopen
  · -- постоянная функция: f = C w, степень не положительна
    exfalso
    have hconst : f = C w := Polynomial.funext fun z => by rw [eval_C]; exact hw z
    rw [hconst] at hf
    exact absurd hf (not_lt.mpr degree_C_le)
  · -- образ открыт (открытое отображение) и замкнут (собственное отображение)
    have hO : IsOpen (Set.range fun z => f.eval z) := hopen.isOpen_range
    have hC : IsClosed (Set.range fun z => f.eval z) := f.isClosedMap_eval.isClosed_range
    have hclopen : IsClopen (Set.range fun z => f.eval z) := ⟨hC, hO⟩
    -- ℂ связно: непустое открыто-замкнутое множество — всё ℂ
    rcases isClopen_iff.mp hclopen with h | h
    · exact absurd h (Set.range_nonempty _).ne_empty
    · have h0 : (0 : ℂ) ∈ Set.range fun z => f.eval z := by
        rw [h]
        exact Set.mem_univ _
      obtain ⟨z, hz⟩ := h0
      exact ⟨z, hz⟩

end Tensor.Cells.FTA.A3
