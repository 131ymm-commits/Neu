/-!
# Мир печатается впереди игрока

Программа запускается. Из прошлого запуска известно, какие куски ей понадобятся и когда: кусок `(b, t)` надо
поднимать `b` тактов, и нужен он на такте `t`. Поднимать начинаем сразу все, по очереди, не дожидаясь касаний.
Если кусок не готов, программа ждёт, и всё дальнейшее сдвигается.

* `wait_eq` — всего она прождёт ровно наибольшее опоздание `late`;
* `order_best` — поднимать в порядке надобности не хуже любого другого порядка (правило Джексона, 1955);
* `pieces_first` — раздавать куски упаковки по мере распаковки не хуже, чем дожидаться её целиком;
* `no_wait` — если к каждому сроку хватает времени на всё, что нужно к нему, ожидания нет совсем. Значит, то, что
  нужно позже, можно хранить на более тесной ступени — бесплатно.
-/
namespace Uia

/-- Наибольшее опоздание при подъёме в порядке списка; `acc` — сколько тактов уже потрачено. -/
def late : Nat → List (Nat × Nat) → Nat
  | _, [] => 0
  | acc, (b, t) :: rest => max (acc + b - t) (late (acc + b) rest)

/-- Прямой счёт: `d` — на сколько программа уже опаздывает. Кусок готов на такте `acc + b`, нужен на `t + d`. -/
def waitFrom : Nat → Nat → List (Nat × Nat) → Nat
  | _, d, [] => d
  | acc, d, (b, t) :: rest => waitFrom (acc + b) (d + (acc + b - (t + d))) rest

theorem waitFrom_eq : ∀ l acc d, waitFrom acc d l = max d (late acc l) := by
  intro l
  induction l with
  | nil => intro acc d; simp [waitFrom, late]
  | cons h rest ih => intro acc d; obtain ⟨b, t⟩ := h; simp only [waitFrom, late, ih]; omega

/-- Ожидание за весь запуск равно наибольшему опозданию. -/
theorem wait_eq (l : List (Nat × Nat)) : waitFrom 0 0 l = late 0 l := by simp [waitFrom_eq]

/-- Сколько работы нужно закончить к такту `t`. -/
def due (l : List (Nat × Nat)) (t : Nat) : Nat := ((l.filter (fun x => x.2 ≤ t)).map (·.1)).sum

theorem due_perm {l m : List (Nat × Nat)} (h : l.Perm m) (t : Nat) : due l t = due m t :=
  ((h.filter _).map _).sum_nat

theorem due_none (l : List (Nat × Nat)) (t : Nat) (h : ¬ ∃ x ∈ l, x.2 ≤ t) : due l t = 0 := by
  have : l.filter (fun x => x.2 ≤ t) = [] := by
    simp only [List.filter_eq_nil_iff, decide_eq_true_eq]
    exact fun x hx hc => h ⟨x, hx, hc⟩
  simp [due, this]

theorem due_cons (b u : Nat) (l : List (Nat × Nat)) (t : Nat) :
    due ((b, u) :: l) t = (if u ≤ t then b else 0) + due l t := by
  by_cases h : u ≤ t <;> simp [due, h]

/-- Работа, нужная к сроку, не помещается раньше — в каком порядке ни поднимай. -/
theorem due_le (D : Nat) : ∀ l acc t, late acc l ≤ D → (∃ x ∈ l, x.2 ≤ t) → acc + due l t ≤ t + D := by
  intro l
  induction l with
  | nil => intro acc t _ h; obtain ⟨x, hx, _⟩ := h; cases hx
  | cons h rest ih =>
      intro acc t hl hx
      obtain ⟨b, u⟩ := h
      simp only [late] at hl
      rw [due_cons]
      by_cases hr : ∃ x ∈ rest, x.2 ≤ t
      · have := ih (acc + b) t (by omega) hr
        split <;> omega
      · rw [due_none rest t hr]
        have hu : u ≤ t := by
          obtain ⟨x, hm, hc⟩ := hx
          rcases List.mem_cons.mp hm with e | e
          · subst e; exact hc
          · exact absurd ⟨x, e, hc⟩ hr
        rw [ite_eq_left hu]; omega

/-- Обратно: если к каждому сроку работа успевает с запасом `D`, порядок надобности укладывается в `D`. -/
theorem late_le (D : Nat) : ∀ l : List (Nat × Nat), l.Pairwise (fun x y => x.2 ≤ y.2) →
    ∀ acc, (∀ t, (∃ x ∈ l, x.2 ≤ t) → acc + due l t ≤ t + D) → late acc l ≤ D := by
  intro l
  induction l with
  | nil => intro _ acc _; simp [late]
  | cons h rest ih =>
      intro hs acc hd
      obtain ⟨b, u⟩ := h
      have hp := List.pairwise_cons.mp hs
      have h1 := hd u ⟨(b, u), by simp, Nat.le_refl u⟩
      rw [due_cons, ite_eq_left (Nat.le_refl u)] at h1
      have h2 := ih hp.2 (acc + b) (fun t ⟨x, hx, hc⟩ => by
        have := hd t ⟨x, List.mem_cons_of_mem _ hx, hc⟩
        rw [due_cons, ite_eq_left (Nat.le_trans (hp.1 x hx) hc)] at this
        omega)
      simp only [late]; omega

/-- **Порядок надобности не хуже любого другого.** -/
theorem order_best {l m : List (Nat × Nat)} (hs : l.Pairwise (fun x y => x.2 ≤ y.2)) (h : l.Perm m) :
    late 0 l ≤ late 0 m :=
  late_le _ l hs 0 fun t ⟨x, hx, hc⟩ => by
    rw [due_perm h]
    exact due_le _ m 0 t (Nat.le_refl _) ⟨x, h.mem_iff.mp hx, hc⟩

/-- **Кусками не хуже.** Упаковка из кусков `p`, самый ранний из которых нужен не раньше `t`, целиком готова через сумму
их подъёмов. Отдавая куски по мере распаковки, программа прождёт не больше. -/
theorem pieces_first (t : Nat) (rest : List (Nat × Nat)) : ∀ (p : List (Nat × Nat)) (acc : Nat),
    (∀ x ∈ p, t ≤ x.2) → late acc (p ++ rest) ≤ late acc (((p.map (·.1)).sum, t) :: rest) := by
  intro p
  induction p with
  | nil => intro acc _; simp [late, Nat.le_max_right]
  | cons h p ih =>
      intro acc hp
      obtain ⟨b, u⟩ := h
      have h1 := ih (acc + b) fun x hx => hp x (List.mem_cons_of_mem _ hx)
      have h2 : t ≤ u := hp (b, u) (by simp)
      simp only [List.cons_append, late, List.map_cons, List.sum_cons, Nat.add_assoc] at h1 ⊢
      omega

/-- **Без ожидания.** К каждому сроку успевает всё нужное к нему — программа не ждёт ни такта. -/
theorem no_wait {l : List (Nat × Nat)} (hs : l.Pairwise (fun x y => x.2 ≤ y.2))
    (h : ∀ t, (∃ x ∈ l, x.2 ≤ t) → due l t ≤ t) : waitFrom 0 0 l = 0 := by
  rw [wait_eq]
  exact Nat.le_zero.mp (late_le 0 l hs 0 fun t hx => by simpa using h t hx)

end Uia
