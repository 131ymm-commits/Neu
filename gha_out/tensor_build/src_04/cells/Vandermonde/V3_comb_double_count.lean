import Tensor

/-! TENSOR
row: Vandermonde
plan: V3
domain: comb
ns: Tensor.Cells.Vandermonde.V3
thm: Tensor.Cells.Vandermonde.V3.cell
idea: двойной счёт: k-подмножества несвязного объединения Fin m ⊕ Fin n (их C(m + n, k)) разбиваются по паре (число элементов из первой части, из второй); слой (i, j) находится в биекции с парами (i-подмножество Fin m, j-подмножество Fin n), их C(m, i)·C(n, j)
source: двойной счёт [по памяти]
expect: accept
-/

namespace Tensor.Cells.Vandermonde.V3

theorem cell : Tensor.Rows.Vandermonde := by
  intro m n k
  -- C(m + n, k) — число k-подмножеств Fin m ⊕ Fin n
  have hU : (m + n).choose k =
      (Finset.powersetCard k (Finset.univ : Finset (Fin m ⊕ Fin n))).card := by
    rw [Finset.card_powersetCard, Finset.card_univ, Fintype.card_sum, Fintype.card_fin,
      Fintype.card_fin]
  -- подмножество ↦ (сколько элементов из первой части, сколько из второй)
  have hmaps : Set.MapsTo (fun T : Finset (Fin m ⊕ Fin n) => (T.toLeft.card, T.toRight.card))
      (Finset.powersetCard k (Finset.univ : Finset (Fin m ⊕ Fin n)) : Set (Finset (Fin m ⊕ Fin n)))
      (Finset.HasAntidiagonal.antidiagonal k : Set (ℕ × ℕ)) := by
    intro T hT
    have hT' := Finset.mem_powersetCard.mp (Finset.mem_coe.mp hT)
    apply Finset.mem_coe.mpr
    rw [Finset.HasAntidiagonal.mem_antidiagonal]
    show T.toLeft.card + T.toRight.card = k
    rw [Finset.card_toLeft_add_card_toRight, hT'.2]
  rw [hU, Finset.card_eq_sum_card_fiberwise hmaps]
  apply Finset.sum_congr rfl
  intro ij hij
  rw [Finset.HasAntidiagonal.mem_antidiagonal] at hij
  -- слой (i, j) равномощен парам (i-подмножество Fin m, j-подмножество Fin n)
  have hprod : m.choose ij.1 * n.choose ij.2 =
      ((Finset.powersetCard ij.1 (Finset.univ : Finset (Fin m))) ×ˢ
        (Finset.powersetCard ij.2 (Finset.univ : Finset (Fin n)))).card := by
    rw [Finset.card_product, Finset.card_powersetCard, Finset.card_powersetCard, Finset.card_univ,
      Finset.card_univ, Fintype.card_fin, Fintype.card_fin]
  rw [hprod]
  apply Finset.card_nbij' (fun T : Finset (Fin m ⊕ Fin n) => (T.toLeft, T.toRight))
    (fun ST : Finset (Fin m) × Finset (Fin n) => ST.1.disjSum ST.2)
  · intro T hT
    have hT' := Finset.mem_filter.mp (Finset.mem_coe.mp hT)
    have h1 : (T.toLeft.card, T.toRight.card) = ij := hT'.2
    apply Finset.mem_coe.mpr
    rw [Finset.mem_product, Finset.mem_powersetCard, Finset.mem_powersetCard]
    exact ⟨⟨Finset.subset_univ _, congrArg Prod.fst h1⟩,
      ⟨Finset.subset_univ _, congrArg Prod.snd h1⟩⟩
  · intro ST hST
    have hST' := Finset.mem_product.mp (Finset.mem_coe.mp hST)
    have h1 : ST.1.card = ij.1 := (Finset.mem_powersetCard.mp hST'.1).2
    have h2 : ST.2.card = ij.2 := (Finset.mem_powersetCard.mp hST'.2).2
    apply Finset.mem_coe.mpr
    rw [Finset.mem_filter, Finset.mem_powersetCard]
    refine ⟨⟨Finset.subset_univ _, ?_⟩, ?_⟩
    · show (ST.1.disjSum ST.2).card = k
      rw [Finset.card_disjSum, h1, h2, hij]
    · show ((ST.1.disjSum ST.2).toLeft.card, (ST.1.disjSum ST.2).toRight.card) = ij
      simp only [Finset.toLeft_disjSum, Finset.toRight_disjSum, h1, h2, Prod.mk.eta]
  · intro T _
    exact Finset.toLeft_disjSum_toRight
  · intro ST _
    show ((ST.1.disjSum ST.2).toLeft, (ST.1.disjSum ST.2).toRight) = ST
    simp only [Finset.toLeft_disjSum, Finset.toRight_disjSum, Prod.mk.eta]

end Tensor.Cells.Vandermonde.V3
