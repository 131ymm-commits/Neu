import Uia.Safe

/-!
# Опора: упаковка читается, только пока цел её образец

Похожую упаковку выгодно хранить отличием от другой, образца. Тогда содержимое места зависит уже не только от него
самого: убери образец — и чужая страница станет мусором. Здесь доказано, что одного запрета хватает: не освобождать
место, на которое опирается хоть одно живое. С ним полка с опорами ведёт себя в точности как среда из `Safe`, и главная
теорема переносится на неё целиком. Глубина опоры и то, кто кому образец, — снова дело ума, для сохранности они не важны.
-/
namespace Uia
variable {L X : Type} {n : Nat}

/-- Полка: что записано в местах, какие места живы, какие образцы нужны месту и где искать страницу. -/
structure Shelf (L X : Type) (n : Nat) where
  data : L → Option X
  needs : L → List L
  live : List L
  table : Fin n → Entry L X

/-- Из места читается записанное, если живы и оно само, и все его образцы; иначе не читается ничего. -/
def Shelf.cells [DecidableEq L] (s : Shelf L X n) (l : L) : Option X :=
  if l ∈ s.live ∧ ∀ b ∈ s.needs l, b ∈ s.live then s.data l else none

/-- Та же полка глазами читателя. -/
def Shelf.env [DecidableEq L] (s : Shelf L X n) : Env L X n := { cells := s.cells, table := s.table }

/-- На место опирается живое. -/
def Shelf.leaned [DecidableEq L] (s : Shelf L X n) (b : L) : Bool := s.live.any fun l => (s.needs l).contains b

/-- Просьбы ума к полке: дописать места вместе с их опорой, перевести страницу, освободить. -/
inductive Wish (L X : Type) (n : Nat) where
  | write (fresh : List L) (data : L → Option X) (needs : L → List L)
  | move (i : Fin n) (l : L)
  | free (these : L → Bool)

def Shelf.step [DecidableEq L] [DecidableEq X] (s : Shelf L X n) : Wish L X n → Shelf L X n
  | .write fresh data needs =>
      { s with
        data := fun l => if l ∈ s.live then s.data l else data l
        needs := fun l => if l ∈ s.live then s.needs l else needs l
        live := s.live ++ fresh }
  | .move i l =>
      if s.cells l = s.env.read i then { s with table := fun j => if j = i then .at l else s.table j } else s
  | .free these => { s with live := s.live.filter fun l => !(these l && !s.env.used l && !s.leaned l) }

def Shelf.run [DecidableEq L] [DecidableEq X] (s : Shelf L X n) (wishes : List (Wish L X n)) : Shelf L X n :=
  wishes.foldl Shelf.step s

/-- Прочитанное до записи новых мест читается и после неё. -/
theorem cells_write [DecidableEq L] [DecidableEq X] (s : Shelf L X n) (fresh : List L) (data : L → Option X)
    (needs : L → List L) (l : L) (x : X) (h : s.cells l = some x) :
    (s.step (.write fresh data needs)).cells l = some x := by
  simp only [Shelf.cells, Shelf.step] at h ⊢
  split at h
  · rename_i hl
    simpa [hl.1, h] using fun b hb hn => absurd (hl.2 b hb) hn
  · simp at h

/-- **Опору не выбить.** Освобождение с двумя запретами меняет для читателя ровно освобождённые места. -/
theorem cells_free [DecidableEq L] [DecidableEq X] (s : Shelf L X n) (these : L → Bool) (l : L) :
    (s.step (.free these)).cells l = if these l && !s.env.used l && !s.leaned l then none else s.cells l := by
  simp only [Shelf.cells, Shelf.step, List.mem_filter]
  by_cases hl : l ∈ s.live
  · by_cases go : (these l && !s.env.used l && !s.leaned l) = true
    · simp [hl, go]
    · have stay : ∀ b ∈ s.needs l, (!(these b && !s.env.used b && !s.leaned b)) = true := by
        intro b hb
        have : s.leaned b = true := by
          simp only [Shelf.leaned, List.any_eq_true]
          exact ⟨l, hl, by simpa using hb⟩
        simp [this]
      have same : ((l ∈ s.live ∧ (!(these l && !s.env.used l && !s.leaned l)) = true) ∧
          ∀ b ∈ s.needs l, b ∈ s.live ∧ (!(these b && !s.env.used b && !s.leaned b)) = true) ↔
          (l ∈ s.live ∧ ∀ b ∈ s.needs l, b ∈ s.live) := by
        constructor
        · exact fun h => ⟨h.1.1, fun b hb => (h.2 b hb).1⟩
        · exact fun h => ⟨⟨h.1, by rw [Bool.not_eq_true] at go; rw [go]; rfl⟩, fun b hb => ⟨h.2 b hb, stay b hb⟩⟩
      rw [ite_eq_right go]
      simp only [same]
  · simp [hl]

/-- Каждая просьба к полке для читателя — просьба к среде из `Safe`. -/
theorem wish_is_ask [DecidableEq L] [DecidableEq X] (s : Shelf L X n) (w : Wish L X n) :
    ∃ a : Ask L X n, (s.step w).env = s.env.step a := by
  cases w with
  | write fresh data needs =>
      refine ⟨.write (s.step (.write fresh data needs)).cells, ?_⟩
      simp only [Shelf.env, Env.step]
      congr 1
      funext l
      cases h : s.cells l with
      | none => simp
      | some x => simp [cells_write s fresh data needs l x h]
  | move i l =>
      refine ⟨.move i l, ?_⟩
      simp only [Shelf.step, Env.step]
      by_cases h : s.cells l = s.env.read i
      · rw [ite_eq_left h, ite_eq_left (show s.env.cells l = s.env.read i from h)]; rfl
      · rw [ite_eq_right h, ite_eq_right (show ¬ s.env.cells l = s.env.read i from h)]
  | free these =>
      refine ⟨.free fun l => these l && !s.leaned l, ?_⟩
      simp only [Shelf.env, Env.step]
      congr 1
      funext l
      rw [cells_free]
      have : (these l && !s.env.used l && !s.leaned l) = (these l && !s.leaned l && !s.env.used l) := by
        cases these l <;> cases s.env.used l <;> cases s.leaned l <;> rfl
      rw [this]
      rfl

/-- **Главное для полки с опорами.** После любой череды любых просьб каждая страница читается прежней. -/
theorem shelf_sound [DecidableEq L] [DecidableEq X] {x : Fin n → X} (wishes : List (Wish L X n)) :
    ∀ {s : Shelf L X n}, s.env.Sound x → (s.run wishes).env.Sound x := by
  induction wishes with
  | nil => intro s h; exact h
  | cons w rest ih =>
      intro s h
      obtain ⟨a, ha⟩ := wish_is_ask s w
      exact ih (by rw [ha]; exact step_sound h a)

/-- Запрет не лишний: если освободить образец, на который опираются, верная полка перестаёт читаться. -/
theorem leaning_matters : ∃ s : Shelf Bool Nat 1, s.env.Sound (fun _ => 7) ∧
    ¬ ({ s with live := s.live.filter fun l => !(!s.env.used l) } : Shelf Bool Nat 1).env.Sound (fun _ => 7) := by
  refine ⟨{ data := fun _ => some 7, needs := fun l => if l then [false] else [], live := [true, false], table := fun _ => .at true }, ?_, ?_⟩
  · intro i; rfl
  · intro h; exact absurd (h 0) (by decide)

end Uia
