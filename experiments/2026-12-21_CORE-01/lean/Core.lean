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
  | cons d ds ih => simp only [List.foldl]; rw [step, ← ih, Nat.mod_mod]

/-- Договор ядра: ответ ядра = значение числа по модулю m. -/
theorem core_correct (m : Nat) (ds : List Nat) : core m ds = val ds % m := by
  have h := core_gen m ds 0; simp only [Nat.zero_mod] at h; exact h

/-- Ввод: строки «m цифры» (цифры от старшей, слитно); вывод: ответ ядра. -/
def main : IO Unit := do
  let stdin ← IO.getStdin
  let mut line ← stdin.getLine
  while line != "" do
    match (line.trim.splitOn " ") with
    | [ms, s] => IO.println (core ms.toNat! (s.toList.map (fun c => c.toNat - '0'.toNat)))
    | _ => pure ()
    line ← stdin.getLine
