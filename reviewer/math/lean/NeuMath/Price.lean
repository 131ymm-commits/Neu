import Mathlib

/-!
# Оценщик под отбором: цена выбора лучшего

`Ω` — конечный набор случаев (что выпало судье), `w` — их веса, `ι` — кандидаты. Правда о кандидате — `T i`, ошибка
судьи о нём — `ε ω i`, показанная оценка — `T i + ε ω i`. Выбран `σ ω`. *Самообман* выбора — на сколько оценка
выбранного выше правды о нём: это ровно ошибка судьи о выбранном, `ε ω (σ ω)`.

* `selfDeception_nonneg`, `selfDeception_le_price` — самообман выбора лежит между нулём и *ценой выбора*: средней
  наибольшей из ошибок. Правда кандидатов в цену не входит, а зависимость ошибок — любая.
* `blank_eq_price` — *холостой отбор*: цену видно без правды, по двум оценкам одного судьи.
* `blank_blind` — слепое пятно: ошибки, общей для обеих оценок, холостой отбор не видит.
* `split_zero` — выбор на одной половине, оценка на другой: самообмана от выбора нет.
-/

namespace Neu

open Finset

variable {Ω ι : Type*} [Fintype Ω] [Fintype ι] [Nonempty ι]

/-- Наибольшее из чисел. -/
noncomputable def best (x : ι → ℝ) : ℝ := univ.sup' univ_nonempty x

theorem le_best (x : ι → ℝ) (i : ι) : x i ≤ best x := le_sup' x (mem_univ i)

theorem best_le {x : ι → ℝ} {b : ℝ} (h : ∀ i, x i ≤ b) : best x ≤ b := sup'_le _ _ fun i _ => h i

theorem exists_best (x : ι → ℝ) : ∃ i, best x = x i := by
  obtain ⟨i, -, h⟩ := exists_mem_eq_sup' univ_nonempty x
  exact ⟨i, h⟩

/-- Средний самообман выбора `σ`. -/
def selfDeception (w : Ω → ℝ) (ε : Ω → ι → ℝ) (σ : Ω → ι) : ℝ := ∑ ω, w ω * ε ω (σ ω)

/-- Цена выбора: среднее наибольшей из ошибок. -/
noncomputable def price (w : Ω → ℝ) (ε : Ω → ι → ℝ) : ℝ := ∑ ω, w ω * best (ε ω)

/-- **Выше цены самообман не бывает**, как бы ни выбирали. -/
theorem selfDeception_le_price {w : Ω → ℝ} (hw : ∀ ω, 0 ≤ w ω) (ε : Ω → ι → ℝ) (σ : Ω → ι) :
    selfDeception w ε σ ≤ price w ε :=
  sum_le_sum fun ω _ => mul_le_mul_of_nonneg_left (le_best (ε ω) (σ ω)) (hw ω)

/-- **Ниже нуля не бывает**: судья в среднем прав о каждом, а берут лучшего по его оценке. -/
theorem selfDeception_nonneg {w : Ω → ℝ} (hw : ∀ ω, 0 ≤ w ω) {ε : Ω → ι → ℝ} {T : ι → ℝ} {σ : Ω → ι}
    (h0 : ∀ i, ∑ ω, w ω * ε ω i = 0) (hσ : ∀ ω i, T i + ε ω i ≤ T (σ ω) + ε ω (σ ω)) :
    0 ≤ selfDeception w ε σ := by
  obtain ⟨j, hj⟩ := exists_best T
  have hT : ∀ i, T i ≤ T j := fun i => (le_best T i).trans hj.le
  have key : ∑ ω, w ω * ε ω j ≤ ∑ ω, w ω * ε ω (σ ω) :=
    sum_le_sum fun ω _ => mul_le_mul_of_nonneg_left (by linarith [hσ ω j, hT (σ ω)]) (hw ω)
  rw [h0 j] at key
  exact key

/-- Если кандидаты равны, выбор лучшего платит цену целиком: граница достигается. -/
theorem selfDeception_eq_price {w : Ω → ℝ} {ε : Ω → ι → ℝ} {σ : Ω → ι}
    (hσ : ∀ ω i, ε ω i ≤ ε ω (σ ω)) : selfDeception w ε σ = price w ε := by
  refine sum_congr rfl fun ω _ => ?_
  have h : best (ε ω) = ε ω (σ ω) := le_antisymm (best_le (hσ ω)) (le_best (ε ω) (σ ω))
  rw [h]

/-- Ошибки симметричны (`τ` меняет знак всех сразу и сохраняет веса) — цена равна половине среднего размаха. -/
theorem price_eq_half_range {w : Ω → ℝ} {ε : Ω → ι → ℝ} (τ : Equiv.Perm Ω)
    (hw : ∀ ω, w (τ ω) = w ω) (hε : ∀ ω i, ε (τ ω) i = -ε ω i) :
    price w ε = (∑ ω, w ω * (best (ε ω) + best (fun i => -ε ω i))) / 2 := by
  have h : price w ε = ∑ ω, w ω * best (fun i => -ε ω i) := by
    unfold price
    refine (Fintype.sum_equiv τ _ _ fun ω => ?_).symm
    have e : ε (τ ω) = fun i => -ε ω i := funext (hε ω)
    rw [hw, e]
  have h2 : ∑ ω, w ω * (best (ε ω) + best (fun i => -ε ω i)) =
      price w ε + ∑ ω, w ω * best (fun i => -ε ω i) := by
    unfold price
    rw [← sum_add_distrib]
    exact sum_congr rfl fun ω _ => mul_add _ _ _
  rw [h2, ← h]
  ring

/-- Что видно без правды: половина разности двух независимых оценок одного судьи. Правда `μ` сокращается. -/
noncomputable def blank (w : Ω → ℝ) (ε : Ω → ι → ℝ) (μ : ι → ℝ) : ℝ :=
  price (fun p : Ω × Ω => w p.1 * w p.2) (fun p i => ((μ i + ε p.1 i) - (μ i + ε p.2 i)) / 2)

/-- **Холостой отбор.** Ошибки симметричны — выбор лучшего по половине разности двух оценок стоит ровно столько,
сколько выбор лучшего по их среднему. Левую часть считают без правды. -/
theorem blank_eq_price {w : Ω → ℝ} {ε : Ω → ι → ℝ} (μ : ι → ℝ) (τ : Equiv.Perm Ω)
    (hw : ∀ ω, w (τ ω) = w ω) (hε : ∀ ω i, ε (τ ω) i = -ε ω i) :
    blank w ε μ = price (fun p : Ω × Ω => w p.1 * w p.2) (fun p i => (ε p.1 i + ε p.2 i) / 2) := by
  unfold blank price
  refine Fintype.sum_equiv ((Equiv.refl Ω).prodCongr τ) _ _ fun p => ?_
  show w p.1 * w p.2 * best (fun i => ((μ i + ε p.1 i) - (μ i + ε p.2 i)) / 2) =
    w p.1 * w (τ p.2) * best (fun i => (ε p.1 i + ε (τ p.2) i) / 2)
  have h : (fun i => ((μ i + ε p.1 i) - (μ i + ε p.2 i)) / 2) = fun i => (ε p.1 i + ε (τ p.2) i) / 2 := by
    funext i
    rw [hε]
    ring
  rw [hw, h]

/-- Без симметрии холостой отбор занижает цену одной оценки не больше чем вдвое. -/
theorem price_le_two_blank {w : Ω → ℝ} (hw : ∀ ω, 0 ≤ w ω) (h1 : ∑ ω, w ω = 1) {ε : Ω → ι → ℝ}
    (h0 : ∀ i, ∑ ω, w ω * ε ω i = 0) (μ : ι → ℝ) : price w ε ≤ 2 * blank w ε μ := by
  have step : ∀ a, best (ε a) ≤ ∑ b, w b * (2 * best (fun i => ((μ i + ε a i) - (μ i + ε b i)) / 2)) := by
    intro a
    refine best_le fun i => ?_
    have e : ∑ b, w b * (2 * (((μ i + ε a i) - (μ i + ε b i)) / 2)) = ε a i := by
      have r : ∀ b, w b * (2 * (((μ i + ε a i) - (μ i + ε b i)) / 2)) = w b * ε a i - w b * ε b i :=
        fun b => by ring
      simp only [r, sum_sub_distrib, h0, ← sum_mul, h1, one_mul, sub_zero]
    rw [← e]
    exact sum_le_sum fun b _ => mul_le_mul_of_nonneg_left (mul_le_mul_of_nonneg_left
      (le_best (fun i => ((μ i + ε a i) - (μ i + ε b i)) / 2) i) (by norm_num)) (hw b)
  have sum : 2 * blank w ε μ =
      ∑ a, w a * ∑ b, w b * (2 * best (fun i => ((μ i + ε a i) - (μ i + ε b i)) / 2)) := by
    unfold blank price
    rw [Fintype.sum_prod_type, mul_sum]
    refine sum_congr rfl fun a _ => ?_
    rw [mul_sum, mul_sum]
    refine sum_congr rfl fun b _ => ?_
    show 2 * (w a * w b * best (fun i => ((μ i + ε a i) - (μ i + ε b i)) / 2)) =
      w a * (w b * (2 * best (fun i => ((μ i + ε a i) - (μ i + ε b i)) / 2)))
    ring
  rw [sum]
  exact sum_le_sum fun a _ => mul_le_mul_of_nonneg_left (step a) (hw a)

/-- **Слепое пятно.** Судья, который сверх того завышает каждого на `c`, даёт тот же холостой счёт, а самообман его
больше ровно на `c`. -/
theorem blank_blind {w : Ω → ℝ} (h1 : ∑ ω, w ω = 1) (ε : Ω → ι → ℝ) (μ : ι → ℝ) (σ : Ω → ι) (c : ℝ) :
    blank w (fun ω i => ε ω i + c) μ = blank w ε μ ∧
      selfDeception w (fun ω i => ε ω i + c) σ = selfDeception w ε σ + c := by
  constructor
  · unfold blank
    congr 1
    funext p i
    ring
  · unfold selfDeception
    simp only [mul_add, sum_add_distrib, ← sum_mul, h1, one_mul]

omit [Fintype ι] [Nonempty ι] in
/-- **Разделение.** Выбирают на одних случаях, оценивают на других: самообмана от выбора нет, как бы ни выбирали. -/
theorem split_zero {Ω' : Type*} [Fintype Ω'] (w : Ω → ℝ) {v : Ω' → ℝ} {ε : Ω' → ι → ℝ}
    (h0 : ∀ i, ∑ ω, v ω * ε ω i = 0) (σ : Ω → ι) :
    ∑ p : Ω × Ω', w p.1 * v p.2 * ε p.2 (σ p.1) = 0 := by
  rw [Fintype.sum_prod_type]
  refine sum_eq_zero fun a _ => ?_
  have r : ∀ b, w a * v b * ε b (σ a) = w a * (v b * ε b (σ a)) := fun b => mul_assoc _ _ _
  show ∑ b, w a * v b * ε b (σ a) = 0
  simp only [r, ← mul_sum, h0, mul_zero]

/-- Смесь кандидатов не выше лучшего из них: усреднение ответов цены выбора не добавляет. -/
theorem mix_le_best {x l : ι → ℝ} (h0 : ∀ i, 0 ≤ l i) (h1 : ∑ i, l i = 1) : ∑ i, l i * x i ≤ best x := by
  calc ∑ i, l i * x i ≤ ∑ i, l i * best x :=
        sum_le_sum fun i _ => mul_le_mul_of_nonneg_left (le_best x i) (h0 i)
    _ = best x := by rw [← sum_mul, h1, one_mul]

/-- Размах тройки — половина суммы попарных расстояний: выбор из трёх стоит половину трёх попарных выборов. -/
theorem range_three (a b c : ℝ) :
    max a (max b c) + max (-a) (max (-b) (-c)) = (|a - b| + |b - c| + |c - a|) / 2 := by
  rcases le_total a b with h1 | h1 <;> rcases le_total b c with h2 | h2 <;> rcases le_total a c with h3 | h3 <;>
    simp [h1, h2, h3, abs_of_nonneg, abs_of_nonpos] <;> linarith

end Neu
