/-!
# Сохранность: ум может ошибаться как угодно, чтение вернёт те же байты

Среда хранит страницы. Как их переставить, чем сжать, что с чем склеить и когда переложить, решает «ум»:
правило, чужая программа, нейросеть — всё равно. Ему ничего не доверяется. Каждая его просьба проходит одну
сверку, и здесь доказано, что этой сверки достаточно.

Допущение ровно одно и названо прямо: из места `l` каждый раз читается одно и то же (`cells` — функция).
Порчу самого диска эта теорема не лечит, для неё в хранилище лежат контрольные суммы.
-/
namespace Uia

/-- Запись таблицы: страница лежит в месте `l` или прямо здесь, как есть. -/
inductive Entry (L X : Type) where
  | at (l : L)
  | plain (x : X)
deriving DecidableEq

/-- Среда: что читается из каждого места (`none` — места нет) и где искать каждую из `n` страниц. -/
structure Env (L X : Type) (n : Nat) where
  cells : L → Option X
  table : Fin n → Entry L X

variable {L X : Type} {n : Nat}

/-- Чтение страницы — то, что видит программа. -/
def Env.read (e : Env L X n) (i : Fin n) : Option X :=
  match e.table i with
  | .at l => e.cells l
  | .plain x => some x

/-- Среда верна содержимому `x`: каждая страница читается и равна исходной. -/
def Env.Sound (e : Env L X n) (x : Fin n → X) : Prop := ∀ i, e.read i = some (x i)

/-- На место кто-то ссылается. -/
def Env.used [DecidableEq L] [DecidableEq X] (e : Env L X n) (l : L) : Bool :=
  decide (∃ i, e.table i = .at l)

/-- Просьбы ума. Ни в одной нет обещания, что она разумна. -/
inductive Ask (L X : Type) (n : Nat) where
  /-- Дописать новые места; `new l` — то, что оттуда на деле прочтётся, хоть бы и мусор. -/
  | write (new : L → Option X)
  /-- Пусть страница `i` читается из места `l`. -/
  | move (i : Fin n) (l : L)
  /-- Освободить места. -/
  | free (these : L → Bool)

/-- Как среда исполняет просьбу. Три запрета: не писать поверх, не переводить страницу туда, где читается
другое, не освобождать место, на которое ссылаются. -/
def Env.step [DecidableEq L] [DecidableEq X] (e : Env L X n) : Ask L X n → Env L X n
  | .write new => { e with cells := fun l => (e.cells l).or (new l) }
  | .move i l =>
      if e.cells l = e.read i then { e with table := fun j => if j = i then .at l else e.table j } else e
  | .free these => { e with cells := fun l => if these l && !e.used l then none else e.cells l }

def Env.run [DecidableEq L] [DecidableEq X] (e : Env L X n) (asks : List (Ask L X n)) : Env L X n :=
  asks.foldl Env.step e

/-- Одна просьба, какой бы она ни была, верную среду не портит. -/
theorem step_sound [DecidableEq L] [DecidableEq X] {e : Env L X n} {x : Fin n → X}
    (h : e.Sound x) (a : Ask L X n) : (e.step a).Sound x := by
  intro i
  have hi := h i
  cases a with
  | write new =>
      simp only [Env.read, Env.step] at hi ⊢
      split at hi <;> simp_all
  | move j l =>
      simp only [Env.step]
      split
      · rename_i hl
        by_cases hij : i = j
        · subst hij; simpa [Env.read, hl] using hi
        · simpa [Env.read, hij] using hi
      · exact hi
  | free these =>
      have hu : ∀ l, e.table i = .at l → e.used l = true := fun l hl => by
        simpa [Env.used] using ⟨i, hl⟩
      simp only [Env.read, Env.step] at hi ⊢
      split at hi
      · rename_i l hl; simp_all
      · simp_all

/-- **Главное.** После любой череды любых просьб каждая страница читается прежней. -/
theorem run_sound [DecidableEq L] [DecidableEq X] {x : Fin n → X} (asks : List (Ask L X n)) :
    ∀ {e : Env L X n}, e.Sound x → (e.run asks).Sound x := by
  induction asks with
  | nil => intro e h; exact h
  | cons a rest ih => intro e h; exact ih (step_sound h a)

/-- Обрыв посреди работы: выполнено сколько-то первых просьб — содержимое цело. -/
theorem crash_sound [DecidableEq L] [DecidableEq X] {e : Env L X n} {x : Fin n → X}
    (h : e.Sound x) (asks : List (Ask L X n)) (k : Nat) : (e.run (asks.take k)).Sound x :=
  run_sound _ h

/-- Пустая среда, где всё лежит как есть, верна; с неё архив и начинается. -/
theorem plain_sound (x : Fin n → X) :
    (Env.Sound { cells := fun _ : L => none, table := fun i => .plain (x i) } x) := fun _ => rfl

/-!
## Любой предсказатель обратим

`guess` видит уже прочитанное и называет ожидание. Хранится только отличие от ожидания. Каким бы ни был
`guess` — разность соседей, адреса вызовов, нейросеть, — распаковка вернёт те же данные.
-/

/-- Уложить: вместо буквы её отличие от ожидания. `past` — прочитанное, последнее впереди. -/
def differ (mix : X → X → X) (guess : List X → X) : List X → List X → List X
  | _, [] => []
  | past, x :: rest => mix x (guess past) :: differ mix guess (x :: past) rest

/-- Достать. -/
def restore (unmix : X → X → X) (guess : List X → X) : List X → List X → List X
  | _, [] => []
  | past, y :: rest => let x := unmix y (guess past); x :: restore unmix guess (x :: past) rest

theorem restore_differ (mix unmix : X → X → X) (ok : ∀ x p, unmix (mix x p) p = x) (guess : List X → X) :
    ∀ xs past, restore unmix guess past (differ mix guess past xs) = xs := by
  intro xs
  induction xs with
  | nil => intro past; rfl
  | cons x rest ih => intro past; simp [differ, restore, ok, ih]

/-- **Начало не ждёт конца.** Первые `n` чисел распакованного получаются из первых `n` чисел укладки, что бы ни стояло
в хвосте: он может быть ещё не прочитан или испорчен. Поэтому страницу можно отдать, как только до неё дошли. -/
theorem early_restore (mix unmix : X → X → X) (ok : ∀ x p, unmix (mix x p) p = x) (guess : List X → X) :
    ∀ (n : Nat) (xs past tail : List X),
      (restore unmix guess past ((differ mix guess past xs).take n ++ tail)).take (min n xs.length) = xs.take n := by
  intro n
  induction n with
  | zero => intro xs past tail; simp
  | succ n ih =>
      intro xs past tail
      cases xs with
      | nil => simp
      | cons x rest => simp [differ, restore, ok, ih, Nat.succ_min_succ]

/-- То же для байтов. -/
theorem bytes_restore (guess : List UInt8 → UInt8) (xs : List UInt8) :
    restore (· - ·) guess [] (differ (· + ·) guess [] xs) = xs :=
  restore_differ _ _ (fun x p => by simp) guess xs []

end Uia
