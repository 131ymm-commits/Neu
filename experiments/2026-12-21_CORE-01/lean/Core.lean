/-! Ядро малыша на Lean (CORE-01). Считает a mod m по цифрам от старшей, как читает малыш,
и доказывает: ответ ядра = математика (значение числа mod m). Без mathlib. -/


/-- Значение числа по цифрам от старшей: свёртка слева. -/
def val (ds : List Nat) : Nat := ds.foldl (fun x d => 10 * x + d) 0

/-- Ядро: та же свёртка, но остаток берётся на каждом шаге (память ядра — только остаток). -/
def core (m : Nat) (ds : List Nat) : Nat := ds.foldl (fun r d => (10 * r + d) % m) 0

theorem step (m x d : Nat) : (10 * (x % m) + d) % m = (10 * x + d) % m := by
  rw [Nat.add_mod, Nat.mul_mod, Nat.mod_mod, ← Nat.mul_mod, ← Nat.add_mod]

theorem core_gen (m : Nat) (ds : List Nat) (x : Nat) :
    ds.foldl (fun r d => (10 * r + d) % m) (x % m) = (ds.foldl (fun x d => 10 * x + d) x) % m := by
  induction ds generalizing x with
  | nil => simp
  | cons d ds ih => simp only [List.foldl]; rw [step, ← ih]

/-- Договор ядра: ответ ядра = значение числа по модулю m. -/
theorem core_correct (m : Nat) (ds : List Nat) : core m ds = val ds % m := by
  have h := core_gen m ds 0; simp only [Nat.zero_mod] at h; exact h

def digs (cs : List Char) : List Nat := cs.map (fun c => c.toNat - '0'.toNat)

/-- Ввод: строки «m цифры» (цифры от старшей, слитно); вывод: ответ ядра. Разбор — по списку символов. -/
partial def loop (stdin : IO.FS.Stream) : IO Unit := do
  let line ← stdin.getLine
  if line.isEmpty then return
  let cs := line.toList.filter (fun c => c != '\n' && c != '\r')
  let ms := cs.takeWhile (· != ' ')
  let s := (cs.dropWhile (· != ' ')).drop 1
  IO.println (core (val (digs ms)) (digs s))
  loop stdin

def main : IO Unit := do loop (← IO.getStdin)
