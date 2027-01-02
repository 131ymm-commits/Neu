/-! Ядро CORE-03: машина из K регистров. На каждом шаге (цифры a, b от старшей) все регистры обновляются
одновременно по старым значениям: rᵢ ← (cᵢ·r[srcᵢ] + useᵢ·f1ᵢ·f2ᵢ + use2ᵢ·f3ᵢ) mod M (CORE-05: третье слагаемое — «сложить два регистра»), где множитель f — 1, a, b или регистр.
Ответ — регистр out. Программу выбирает сеть. Здесь — исполнитель; сверка с Python в задании. -/

def fac (a b : Nat) (rs : List Nat) (f : Nat) : Nat :=
  if f == 0 then 1 else if f == 1 then a else if f == 2 then b else rs.getD (f - 3) 0

/-- Инструкция регистра: src (0 — нет, j+1 — регистр j), c, use, f1, f2, use2, f3. -/
def stepReg (M a b : Nat) (rs : List Nat) (ins : List Nat) : Nat :=
  match ins with
  | [src, c, use, f1, f2, use2, f3] =>
      let x := if src == 0 then 0 else rs.getD (src - 1) 0
      (c * x + use * fac a b rs f1 * fac a b rs f2 + use2 * fac a b rs f3) % M
  | _ => 0

def run (M out : Nat) (prog : List (List Nat)) (ab : List (Nat × Nat)) : Nat :=
  let rs := ab.foldl (fun rs (a, b) => prog.map (stepReg M a b rs)) (prog.map (fun _ => 0))
  rs.getD out 0

def digs (cs : List Char) : List Nat := cs.map (fun c => c.toNat - '0'.toNat)
def num (cs : List Char) : Nat := (digs cs).foldl (fun x d => 10 * x + d) 0
def words (cs : List Char) : List (List Char) := (cs.splitOn ' ').filter (· ≠ [])
def chunks7 : List Nat → List (List Nat)
  | a :: b :: c :: d :: e :: f :: g :: rest => [a, b, c, d, e, f, g] :: chunks7 rest
  | _ => []

/-- Ввод: «M out a b k₁ … (7 чисел на регистр)». -/
partial def loop (stdin : IO.FS.Stream) : IO Unit := do
  let line ← stdin.getLine
  if line.isEmpty then return
  match words (line.toList.filter (fun c => c != '\n' && c != '\r')) with
  | m :: o :: a :: b :: rest => IO.println (run (num m) (num o) (chunks7 (rest.map num)) (List.zip (digs a) (digs b)))
  | _ => pure ()
  loop stdin

def main : IO Unit := do loop (← IO.getStdin)
