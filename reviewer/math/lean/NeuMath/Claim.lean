import Mathlib

/-!
# Заявка судьи

Леммы первого раунда математика (02.01.2027), которые были на бумаге, и главное свойство честного судьи.

* `ioi_min`, `ioi_one` — ИОИ не наказывает заниженную заявку; по одному ответу честная заявка хуже нулевой.
* `correct_le_class` — потолок точности без меток: верных ответов не больше, чем в согласованном классе.
* `cap_never_worse`, `cap_closer` — заявка, урезанная этим потолком, не хуже прежней.
* `calibrated_immune` — судья, честный при каждой картине заявок, не обманывается ни при каком выборе по заявкам.
* `gain_share` — сбывается ровно та доля обещанного выигрыша, которую называет наклон правды по заявке.
-/

namespace Neu

/-- ИОИ: незнание плюс самообман; `T` — точность, `C` — заявка. -/
def ioi (T C : ℝ) : ℝ := (1 - T) + max 0 (C - T)

/-- Заявка не выше точности: ИОИ один и тот же, насколько бы её ни занизили. -/
theorem ioi_min {T C : ℝ} (h : C ≤ T) : ioi T C = 1 - T := by
  have a : max 0 (C - T) = 0 := max_eq_left (by linarith)
  unfold ioi
  rw [a, add_zero]

/-- Один ответ, верный с вероятностью `p`, заявка `c`: средний ИОИ растёт с заявкой, и лучшая заявка — ноль, а не `p`. -/
theorem ioi_one {p c : ℝ} (h0 : 0 ≤ c) (h1 : c ≤ 1) :
    p * ioi 1 c + (1 - p) * ioi 0 c = (1 - p) * (1 + c) := by
  have a : max 0 (c - 1) = 0 := max_eq_left (by linarith)
  have b : max 0 (c - 0) = c := by rw [sub_zero]; exact max_eq_right h0
  unfold ioi
  rw [a, b]
  ring

/-- **Потолок точности без меток.** Правда `t` меняется вместе с вопросом. Тогда верные ответы на сдвинутых вопросах
лежат в одном согласованном классе, и их не больше, чем ответов в нём. -/
theorem correct_le_class {G X Y : Type*} [Group G] [MulAction G X] [MulAction G Y] [DecidableEq Y]
    (t f : X → Y) (ht : ∀ (g : G) (x : X), t (g • x) = g • t x) (s : Finset G) (x₀ : X) :
    (s.filter fun g => f (g • x₀) = t (g • x₀)).card ≤
      (s.filter fun g => g⁻¹ • f (g • x₀) = t x₀).card := by
  refine Finset.card_le_card fun g hg => ?_
  rw [Finset.mem_filter] at hg ⊢
  exact ⟨hg.1, by rw [hg.2, ht, inv_smul_smul]⟩

/-- Урезанная заявка не добавляет самообмана. -/
theorem cap_never_worse (c C' T : ℝ) : max 0 (min c C' - T) ≤ max 0 (c - T) :=
  max_le_max_left 0 (by linarith [min_le_left c C'])

/-- Потолок не ниже точности, поэтому урезанная заявка не дальше от неё, чем прежняя. -/
theorem cap_closer {c C' T : ℝ} (h : T ≤ C') : |min c C' - T| ≤ |c - T| := by
  rcases le_total c C' with hc | hc
  · exact (congrArg (fun z => |z - T|) (min_eq_left hc)).le
  · rw [min_eq_right hc, abs_of_nonneg (by linarith), abs_of_nonneg (by linarith)]
    linarith

open Classical in
/-- Если сумма равна нулю при каждой картине заявок и для каждого кандидата, она равна нулю и для выбранного по заявкам. -/
theorem pick_zero {Ω ι : Type*} [Fintype Ω] (c : Ω → ι → ℝ) (F : Ω → ι → ℝ) (pick : (ι → ℝ) → ι)
    (h : ∀ (v : ι → ℝ) (i : ι), ∑ ω ∈ Finset.univ.filter (fun ω => c ω = v), F ω i = 0) :
    ∑ ω, F ω (pick (c ω)) = 0 := by
  rw [← Finset.sum_fiberwise_of_maps_to (s := Finset.univ) (t := Finset.univ.image c) (g := c)
    (fun ω _ => Finset.mem_image_of_mem c (Finset.mem_univ ω))]
  refine Finset.sum_eq_zero fun v _ => ?_
  have e : ∀ ω ∈ Finset.univ.filter (fun ω => c ω = v), F ω (pick (c ω)) = F ω (pick v) := by
    intro ω hω
    rw [(Finset.mem_filter.1 hω).2]
  exact (Finset.sum_congr rfl e).trans (h v (pick v))

open Classical in
/-- **Честный судья.** `Ω` — случаи с весами `w`, `c` — заявки, `y` — правда. При каждой картине заявок заявка в среднем
равна правде. Тогда выбранному кандидату обещано в среднем ровно то, что есть, каким бы ни было правило выбора. -/
theorem calibrated_immune {Ω ι : Type*} [Fintype Ω] (w : Ω → ℝ) (c y : Ω → ι → ℝ) (pick : (ι → ℝ) → ι)
    (h : ∀ (v : ι → ℝ) (i : ι), ∑ ω ∈ Finset.univ.filter (fun ω => c ω = v), w ω * (c ω i - y ω i) = 0) :
    ∑ ω, w ω * (c ω (pick (c ω)) - y ω (pick (c ω))) = 0 :=
  pick_zero c (fun ω i => w ω * (c ω i - y ω i)) pick h

open Classical in
/-- **Сбывается доля `b` обещанного.** `a` — средняя правда набора, `d` — средняя заявка. Правда кандидата над средней
в среднем равна `b`, умноженному на его заявку над средней. Тогда и у выбранного настоящий прирост — доля `b` обещанного. -/
theorem gain_share {Ω ι : Type*} [Fintype Ω] (w : Ω → ℝ) (c y : Ω → ι → ℝ) (a d : Ω → ℝ) (b : ℝ)
    (pick : (ι → ℝ) → ι)
    (h : ∀ (v : ι → ℝ) (i : ι), ∑ ω ∈ Finset.univ.filter (fun ω => c ω = v),
      w ω * ((y ω i - a ω) - b * (c ω i - d ω)) = 0) :
    ∑ ω, w ω * (y ω (pick (c ω)) - a ω) = b * ∑ ω, w ω * (c ω (pick (c ω)) - d ω) := by
  have k : ∑ ω, w ω * ((y ω (pick (c ω)) - a ω) - b * (c ω (pick (c ω)) - d ω)) = 0 :=
    pick_zero c (fun ω i => w ω * ((y ω i - a ω) - b * (c ω i - d ω))) pick h
  have e : ∑ ω, w ω * ((y ω (pick (c ω)) - a ω) - b * (c ω (pick (c ω)) - d ω)) =
      ∑ ω, w ω * (y ω (pick (c ω)) - a ω) - b * ∑ ω, w ω * (c ω (pick (c ω)) - d ω) := by
    rw [Finset.mul_sum, ← Finset.sum_sub_distrib]
    exact Finset.sum_congr rfl fun ω _ => by ring
  rw [e] at k
  linarith

end Neu
