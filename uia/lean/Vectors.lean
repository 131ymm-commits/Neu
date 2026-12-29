import Uia

/-!
Образцы для сверки: те же самые определения, о которых доказаны теоремы, считают ответы на случайных задачах.
Программа на Rust обязана дать те же ответы (`uia/store/tests/lean.rs`). Доказательство о модели ничего не
говорит о программе, пока их не запустили рядом.
-/
open Uia

/-- Простой датчик: один и тот же поток при каждом запуске. -/
def next (x : UInt64) : UInt64 :=
  let x := x ^^^ (x <<< 13); let x := x ^^^ (x >>> 7); x ^^^ (x <<< 17)

abbrev Dice := StateM UInt64
def roll (n : Nat) : Dice Nat := do let x := next (← get); set x; return (x >>> 11).toNat % n
def many {α} (n : Nat) (a : Dice α) : Dice (List α) := (List.range n).mapM fun _ => a

def words (l : List Nat) : String := ",".intercalate (l.map toString)

/-- Ступени любые: ни порядка, ни выпуклости. -/
def ruleLine : Dice String := do
  let n ← roll 6; let big ← roll 3; let top := [10, 1000, 1000000].getD big 10
  let s ← many (n + 1) (roll top); let b ← many (n + 1) (roll (top * 4)); let t ← roll 60
  let f := fun l : List Nat => fun k => l.getD k 0
  return s!"rule {words s} {words b} {t} {rule (f s) (f b) n t} {best (f s) (f b) n t} {ruleCost (f s) (f b) n t}"

def lateLine : Dice String := do
  let n ← roll 9; let l ← many n (do return ((← roll 20), (← roll 90)))
  return s!"late {words (l.map (·.1))}; {words (l.map (·.2))}; {late 0 l} {waitFrom 0 0 l}"

/-- Случайная среда: 4 страницы, 6 мест, буквы 0–2, просьбы без всякого смысла. -/
def envLine : Dice String := do
  let x ← many 4 (roll 3); let k ← roll 14
  let start : Env Nat Nat 4 := { cells := fun _ => none, table := fun i => .plain (x.getD i 0) }
  let ask : Dice (String × Ask Nat Nat 4) := do
    match ← roll 4 with
    | 0 => do
        let new ← many 6 (roll 4)          -- 3 — «ничего не прочтётся»
        return (s!"w{words new}", .write fun l => match new[l]? with | some v => if v = 3 then none else some v | none => none)
    | 3 => do
        let bits ← many 6 (roll 2); return (s!"f{words bits}", .free fun l => bits.getD l 0 = 1)
    | _ => do
        let i ← roll 4; let l ← roll 6; return (s!"m{i},{l}", .move (Fin.ofNat 4 i) l)
  let asks ← many k ask
  let e := start.run (asks.map (·.2))
  let cell := fun l => match e.cells l with | some v => toString v | none => "-"
  let entry := fun i : Fin 4 => match e.table i with | .at l => s!"@{l}" | .plain v => s!"={v}"
  return s!"env {words x} {"/".intercalate (asks.map (·.1))}; {",".intercalate ((List.range 6).map cell)} {",".intercalate ((List.finRange 4).map entry)}"

def main (args : List String) : IO Unit := do
  let n := (args.head?.bind String.toNat?).getD 300
  let (lines, _) := (do return (← many n ruleLine) ++ (← many n lateLine) ++ (← many n envLine) : Dice (List String)).run 88172645463325252
  for l in lines do IO.println l
