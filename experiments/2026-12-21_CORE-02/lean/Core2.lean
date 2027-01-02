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

/-- Машина ядра CORE-02: регистр r, на каждом шаге (цифры aₜ, bₜ от старшей)
r ← (c1·r + c2·aₜ + c3·bₜ + c4·aₜ·bₜ) mod M. Программу (c1, c2, c3, c4, M) выбирает сеть. -/
def machine (c1 c2 c3 c4 M : Nat) (ab : List (Nat × Nat)) : Nat :=
  ab.foldl (fun r (a, b) => (c1 * r + c2 * a + c3 * b + c4 * a * b) % M) 0

/-- Связь с доказанным ядром: программа (10, 1, 0, 0, m) — это core m по цифрам a. -/
theorem machine_mod (m : Nat) (ds : List Nat) :
    machine 10 1 0 0 m (ds.map (fun d => (d, 0))) = val ds % m := by
  rw [← core_correct]; unfold machine core
  induction ds generalizing m <;> simp_all [List.foldl_map]

def words (cs : List Char) : List (List Char) := (cs.splitOn ' ').filter (· ≠ [])

partial def loop (stdin : IO.FS.Stream) : IO Unit := do
  let line ← stdin.getLine
  if line.isEmpty then return
  match words (line.toList.filter (fun c => c != '\n' && c != '\r')) with
  | [c1, c2, c3, c4, m, a, b] =>
      let n := fun w => val (digs w)
      IO.println (machine (n c1) (n c2) (n c3) (n c4) (n m) (List.zip (digs a) (digs b)))
  | _ => pure ()
  loop stdin

def main : IO Unit := do loop (← IO.getStdin)
