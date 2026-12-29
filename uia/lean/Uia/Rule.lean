/-!
# Правило ступеней: когда опускать забытое и во что это обойдётся

Кусок лежит на одной из ступеней `0 … n`. На ступени `k` он занимает `s k` за такт, а поднять его, когда
понадобился, стоит `b k`. Опускать ничего не стоит: это делается в простое. Когда кусок тронут в следующий
раз, неизвестно.

Правило: к такту `t` держать кусок на той ступени, у которой `b k + s k * t` меньше всех. Доказано:
* `rule_two` — правило платит не больше двойной цены того, кто знал срок заранее и выбрал одну ступень;
* `best_le_path` — всезнающему не поможет и любое хождение по ступеням, если подъём стоит ему столько же;
* `no_better` — без знания будущего множитель меньше `2 - 1/B` не обещает никакое правило;
* `heat_mono` — чем чаще трогают, тем не тяжелее ступень.
Про сами числа `s` и `b` не предполагается ничего: ни порядка, ни выпуклости.
-/
namespace Uia

/-- Первый по счёту наименьший из `f 0 … f n`. -/
def argmin (f : Nat → Nat) : Nat → Nat
  | 0 => 0
  | n + 1 => if f (n + 1) < f (argmin f n) then n + 1 else argmin f n

theorem argmin_le (f : Nat → Nat) : ∀ n k, k ≤ n → f (argmin f n) ≤ f k := by
  intro n
  induction n with
  | zero => intro k hk; simp [argmin, Nat.le_zero.mp hk]
  | succ n ih =>
      intro k hk
      simp only [argmin]
      rcases Nat.lt_or_ge k (n + 1) with h | h
      · have := ih k (by omega); split <;> omega
      · have : k = n + 1 := by omega
        subst this; split <;> omega

theorem argmin_mem (f : Nat → Nat) : ∀ n, argmin f n ≤ n := by
  intro n
  induction n with
  | zero => simp [argmin]
  | succ n ih => simp only [argmin]; split <;> omega

variable (s b : Nat → Nat) (n : Nat)

/-- Цена ступени `k`, если кусок пролежал `t` тактов и понадобился. -/
def hold (k t : Nat) : Nat := b k + s k * t

/-- Правило: ступень к такту `t`. -/
def rule (t : Nat) : Nat := argmin (fun k => hold s b k t) n

/-- Цена того, кто знал срок `t` заранее. -/
def best (t : Nat) : Nat := hold s b (rule s b n t) t

theorem best_le {k : Nat} (hk : k ≤ n) (t : Nat) : best s b n t ≤ hold s b k t :=
  argmin_le (fun k => hold s b k t) n k hk

/-- Сколько места занял кусок за `T` тактов при хождении `r` по ступеням. -/
def room (r : Nat → Nat) : Nat → Nat
  | 0 => 0
  | t + 1 => room r t + s (r (t + 1))

/-- Полная цена правила: место за всё время и один подъём в конце. -/
def ruleCost (T : Nat) : Nat := room s (rule s b n) T + b (rule s b n T)

theorem room_le (T : Nat) : room s (rule s b n) T + best s b n 0 ≤ best s b n T := by
  induction T with
  | zero => simp [room]
  | succ t ih =>
      have h : best s b n t ≤ hold s b (rule s b n (t + 1)) t := best_le s b n (argmin_mem _ n) t
      have e : best s b n (t + 1) = hold s b (rule s b n (t + 1)) t + s (rule s b n (t + 1)) := by
        simp [best, hold, Nat.mul_succ, Nat.add_assoc]
      simp only [room]; omega

/-- **Не больше двойной цены всезнающего**, для любых ступеней и любого срока. -/
theorem rule_two (T : Nat) : ruleCost s b n T ≤ 2 * best s b n T := by
  have h := room_le s b n T
  have : b (rule s b n T) ≤ best s b n T := by simp [best, hold]
  simp only [ruleCost]; omega

/-! ## Чем чаще трогают, тем не тяжелее ступень -/

/-- `h` — как часто трогают. Если `k` лучшая при `h`, а `k'` — при большей частоте `h'`, то у `k'`
подъём не дороже, а места она занимает не меньше. -/
theorem heat_mono {h h' k k' : Nat} (hh : h < h')
    (hk : s k + h * b k ≤ s k' + h * b k') (hk' : s k' + h' * b k' ≤ s k + h' * b k) :
    b k' ≤ b k ∧ s k ≤ s k' := by
  obtain ⟨d, rfl⟩ : ∃ d, h' = h + d := ⟨h' - h, by omega⟩
  have hd : 0 < d := by omega
  have e1 : (h + d) * b k' = h * b k' + d * b k' := Nat.add_mul ..
  have e2 : (h + d) * b k = h * b k + d * b k := Nat.add_mul ..
  have hb : b k' ≤ b k := Nat.le_of_mul_le_mul_left (by omega : d * b k' ≤ d * b k) hd
  exact ⟨hb, by have := Nat.mul_le_mul_left h hb; omega⟩

/-! ## Всезнающий, который ходит по ступеням -/

/-- Плата за подъёмы по дороге: с `k t` на `k (t+1)` — разница цен подъёма, вниз бесплатно. -/
def lifts (k : Nat → Nat) : Nat → Nat
  | 0 => 0
  | t + 1 => lifts k t + (b (k t) - b (k (t + 1)))

/-- Полная цена пути `k 0, k 1, …, k T`. -/
def pathCost (k : Nat → Nat) (T : Nat) : Nat := room s k T + lifts b k T + b (k T)

theorem lifts_ge (k : Nat → Nat) : ∀ T t, t ≤ T → b (k t) ≤ lifts b k T + b (k T) := by
  intro T
  induction T with
  | zero => intro t ht; simp [Nat.le_zero.mp ht]
  | succ T ih =>
      intro t ht
      simp only [lifts]
      rcases Nat.lt_or_ge t (T + 1) with h | h
      · have := ih t (by omega); omega
      · have : t = T + 1 := by omega
        subst this; omega

theorem room_ge (r : Nat → Nat) (m : Nat) : ∀ T, (∀ t, 1 ≤ t → t ≤ T → m ≤ s (r t)) → m * T ≤ room s r T := by
  intro T
  induction T with
  | zero => intro _; simp
  | succ T ih =>
      intro h
      have h1 := ih (fun t a c => h t a (by omega))
      have h2 := h (T + 1) (by omega) (by omega)
      simp only [room, Nat.mul_succ]; omega

/-- Любое хождение по ступеням стоит не меньше, чем лучшая одна ступень. -/
theorem best_le_path (k : Nat → Nat) (hk : ∀ t, k t ≤ n) (T : Nat) : best s b n T ≤ pathCost s b k T := by
  cases T with
  | zero =>
      have := best_le s b n (hk 0) 0
      simp only [pathCost, room, lifts, hold] at *; omega
  | succ T =>
      -- `j` — такт, когда кусок занимал меньше всего места
      let j := argmin (fun t => s (k (t + 1))) T + 1
      have hj : j ≤ T + 1 := by have := argmin_mem (fun t => s (k (t + 1))) T; omega
      have low : ∀ t, 1 ≤ t → t ≤ T + 1 → s (k j) ≤ s (k t) := by
        intro t h1 h2
        have := argmin_le (fun t => s (k (t + 1))) T (t - 1) (by omega)
        simpa [j, Nat.sub_add_cancel h1] using this
      have h1 := room_ge s k (s (k j)) (T + 1) low
      have h2 := lifts_ge b k (T + 1) j hj
      have h3 := best_le s b n (hk j) (T + 1)
      simp only [pathCost, hold] at *; omega

/-- Само правило до касания только опускает: подъём с каждым тактом не дешевеет. -/
theorem rule_down (t : Nat) : b (rule s b n t) ≤ b (rule s b n (t + 1)) := by
  have h1 := best_le s b n (argmin_mem (fun k => hold s b k (t + 1)) n) t
  have h2 := best_le s b n (argmin_mem (fun k => hold s b k t) n) (t + 1)
  simp only [best, hold] at h1 h2
  exact (heat_mono b s (h := t) (h' := t + 1) (Nat.lt_succ_self t)
    (by simpa [rule, hold, Nat.mul_comm] using h1) (by simpa [rule, hold, Nat.mul_comm] using h2)).2

/-- Поэтому цена правила — это полная цена его пути, подъёмы по дороге не забыты. -/
theorem rule_path (T : Nat) : pathCost s b (rule s b n) T = ruleCost s b n T := by
  have : ∀ T, lifts b (rule s b n) T = 0 := by
    intro T
    induction T with
    | zero => rfl
    | succ t ih => have := rule_down s b n t; simp only [lifts]; omega
  simp [pathCost, ruleCost, this]

/-- Правило против любого хождения: не больше чем вдвое дороже. -/
theorem rule_two_path (k : Nat → Nat) (hk : ∀ t, k t ≤ n) (T : Nat) :
    ruleCost s b n T ≤ 2 * pathCost s b k T :=
  Nat.le_trans (rule_two s b n T) (Nat.mul_le_mul_left 2 (best_le_path s b n k hk T))

/-- За всю жизнь: сроки `Ts` между касаниями любые, у соперника на каждый срок свой путь. -/
theorem life_two (Ts : List Nat) (k : Nat → Nat → Nat) (hk : ∀ i t, k i t ≤ n) :
    (Ts.map (ruleCost s b n)).sum ≤ 2 * (Ts.map (fun T => pathCost s b (k T) T)).sum := by
  induction Ts with
  | nil => simp
  | cons T rest ih =>
      have := rule_two_path s b n (k T) (hk T) T
      simp only [List.map_cons, List.sum_cons]; omega

/-! ## Лучше двух без знания будущего нельзя

Две ступени: наготове (место 1, подъём 0) и убрано (место 0, подъём `B`). `down t` — решает ли некое правило
держать кусок убранным на такте `t`; будущего оно не видит, поэтому это просто функция такта. -/

/-- Цена такого правила при сроке `T`. -/
def twoCost (down : Nat → Bool) (B : Nat) : Nat → Nat
  | 0 => if down 0 then B else 0
  | T + 1 => (room (fun k => 1 - k) (fun t => if down t then 1 else 0) (T + 1)) + (if down (T + 1) then B else 0)

theorem room_ready (down : Nat → Bool) : ∀ T, (∀ t, 1 ≤ t → t ≤ T → down t = false) →
    room (fun k => 1 - k) (fun t => if down t then 1 else 0) T = T := by
  intro T
  induction T with
  | zero => intro _; rfl
  | succ T ih =>
      intro h
      simp [room, ih (fun t a c => h t a (by omega)), h (T + 1) (by omega) (by omega)]

/-- Для всякого правила найдётся срок, на котором оно платит в `2 - 1/B` раза больше всезнающего,
который берёт `min T B`. Либо кусок наготове дольше `2 * B` тактов, либо он тронут сразу, как убран. -/
theorem no_better (down : Nat → Bool) (B : Nat) (hB : 1 ≤ B) :
    ∃ T, 1 ≤ T ∧ (2 * B - 1) * min T B ≤ B * twoCost down B T := by
  by_cases h : ∃ t, 1 ≤ t ∧ t ≤ 2 * B ∧ down t = true
  · -- первый такт, на котором кусок убран
    have first : ∀ m, (∃ t, 1 ≤ t ∧ t ≤ m ∧ down t = true) →
        ∃ t, 1 ≤ t ∧ t ≤ m ∧ down t = true ∧ ∀ u, 1 ≤ u → u < t → down u = false := by
      intro m
      induction m with
      | zero => rintro ⟨t, a, c, _⟩; omega
      | succ m ih =>
          rintro ⟨t, a, c, d⟩
          by_cases e : ∃ t, 1 ≤ t ∧ t ≤ m ∧ down t = true
          · obtain ⟨u, p, q, r, z⟩ := ih e; exact ⟨u, p, by omega, r, z⟩
          · have ht : t = m + 1 := by
              rcases Nat.lt_or_ge t (m + 1) with g | g
              · exact absurd ⟨t, a, by omega, d⟩ e
              · omega
            subst ht
            refine ⟨m + 1, a, Nat.le_refl _, d, fun u p q => ?_⟩
            cases hu : down u with
            | false => rfl
            | true => exact absurd ⟨u, p, by omega, hu⟩ e
    obtain ⟨t, h1, _, h3, h4⟩ := first _ h
    refine ⟨t, h1, ?_⟩
    obtain ⟨u, rfl⟩ : ∃ u, t = u + 1 := ⟨t - 1, by omega⟩
    have hr := room_ready down u (fun v p q => h4 v p (by omega))
    simp only [twoCost, room, h3, hr, ite_true]
    obtain ⟨c, rfl⟩ : ∃ c, B = c + 1 := ⟨B - 1, by omega⟩
    rcases Nat.le_total (u + 1) (c + 1) with g | g
    · rw [Nat.min_eq_left g]
      obtain ⟨d, hd⟩ : ∃ d, c = u + d := ⟨c - u, by omega⟩
      subst hd
      have : 2 * (u + d + 1) - 1 = 2 * u + 2 * d + 1 := by omega
      rw [this]; grind
    · rw [Nat.min_eq_right g]
      have : 2 * (c + 1) - 1 = 2 * c + 1 := by omega
      rw [this, Nat.mul_comm]
      exact Nat.mul_le_mul_left _ (by omega)
  · refine ⟨2 * B, by omega, ?_⟩
    have hd : ∀ t, 1 ≤ t → t ≤ 2 * B → down t = false := fun t a c => by
      cases hu : down t with
      | false => rfl
      | true => exact absurd ⟨t, a, c, hu⟩ h
    obtain ⟨u, hu⟩ : ∃ u, 2 * B = u + 1 := ⟨2 * B - 1, by omega⟩
    have hr := room_ready down (u + 1) (fun t a c => hd t a (by omega))
    rw [hu]
    simp only [twoCost, hr, hd (u + 1) (by omega) (by omega)]
    rw [Nat.min_eq_right (by omega), Nat.mul_comm]
    exact Nat.mul_le_mul_left _ (by omega)

end Uia
