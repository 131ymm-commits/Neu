import Mathlib
import Tensor.ModuleOf

/-!
# ТЕНЗОР: приёмка клетки

`TensorCheck.tensorReport thm row ns forbidden` печатает одну строку `TENSOR_JSON {…}`:
* `statement_ok` — тип теоремы клетки — ровно константа строки `row`;
* `axioms` — аксиомы, на которые опирается теорема (`sorryAx` — брак);
* `forbidden_hits` — запрещённые опоры строки в полном замыкании зависимостей,
  `forbidden_paths` — цепочка зависимостей до каждой из них,
  `forbidden_missing` — запрещённые имена, которых нет в окружении (список устарел);
* `direct` — прямые опоры объявлений клетки (имена с префиксом `ns`) и модуль каждой.
  Значения неиспользуемых `have` и `let` и аргументы β-редексов с неиспользуемой
  переменной не считаются: в доказательстве они не работают.

Область клетки по модулям считает раннер (`run_cells.py`): здесь только факты из ядра.
-/

open Lean Elab Command

namespace TensorCheck

/-- Константы, на которые выражение опирается. Неиспользуемые `have`/`let` и β-редексы
с неиспользуемой переменной не считаются. -/
partial def usedConsts (e : Expr) (acc : NameSet) : NameSet :=
  match e with
  | .const n _ => acc.insert n
  | .app f a =>
    if e.isAppOfArity `letFun 4 then
      let args := e.getAppArgs
      match args[3]! with
      | .lam _ t b _ =>
        if b.hasLooseBVar 0 then
          usedConsts b (usedConsts t (usedConsts args[2]! acc))
        else
          usedConsts b acc
      | g => usedConsts g (usedConsts args[2]! acc)
    else
      match f with
      | .lam _ t b _ =>
        if b.hasLooseBVar 0 then
          usedConsts b (usedConsts t (usedConsts a acc))
        else
          usedConsts b acc
      | _ => usedConsts f (usedConsts a acc)
  | .lam _ t b _ => usedConsts b (usedConsts t acc)
  | .forallE _ t b _ => usedConsts b (usedConsts t acc)
  | .letE _ t v b _ =>
    if b.hasLooseBVar 0 then
      usedConsts b (usedConsts v (usedConsts t acc))
    else
      usedConsts b acc
  | .mdata _ b => usedConsts b acc
  | .proj _ _ b => usedConsts b acc
  | _ => acc

/-- Значение константы: тело определения или доказательство теоремы. `ConstantInfo.value?`
в Lean 4.36 доказательств не отдаёт (попытка 1 пробы, 10.12.2026), поэтому — разбор по видам,
как в `Lean.collectAxioms`. -/
def valueOf? (ci : ConstantInfo) : Option Expr :=
  match ci with
  | .thmInfo v => some v.value
  | .defnInfo v => some v.value
  | .opaqueInfo v => some v.value
  | _ => none

/-- Объявления клетки (имена с префиксом `ns`) и их внешние прямые опоры. -/
def cellRefs (env : Environment) (ns start : Name) : Array Name × Array Name := Id.run do
  let mut seen : NameSet := {}
  let mut ext : NameSet := {}
  let mut stack : Array Name := #[start]
  while stack.size > 0 do
    let n := stack[stack.size - 1]!
    stack := stack.pop
    unless seen.contains n do
      seen := seen.insert n
      if let some ci := env.find? n then
        let vs : NameSet := match valueOf? ci with
          | some v => usedConsts v {}
          | none => {}
        let deps := usedConsts ci.type vs
        for m in deps.toList do
          if ns.isPrefixOf m then
            stack := stack.push m
          else
            ext := ext.insert m
  return (seen.toList.toArray, ext.toList.toArray)

/-- Полное замыкание зависимостей (типы и значения всех достижимых констант) и для каждой
константы — та, из которой до неё дошли. -/
def depClosure (env : Environment) (start : Name) : NameSet × Array (Name × Name) := Id.run do
  let mut seen : NameSet := {}
  let mut parents : Array (Name × Name) := #[]
  let mut stack : Array (Name × Name) := #[(start, start)]
  while stack.size > 0 do
    let (n, par) := stack[stack.size - 1]!
    stack := stack.pop
    unless seen.contains n do
      seen := seen.insert n
      parents := parents.push (n, par)
      if let some ci := env.find? n then
        for m in ci.type.getUsedConstants do
          unless seen.contains m do
            stack := stack.push (m, n)
        if let some v := valueOf? ci then
          for m in v.getUsedConstants do
            unless seen.contains m do
              stack := stack.push (m, n)
  return (seen, parents)

/-- Цепочка зависимостей от `start` до `target` (не длиннее 60 звеньев). -/
def pathTo (parents : Array (Name × Name)) (start target : Name) : Array Name := Id.run do
  let mut path : Array Name := #[target]
  let mut cur := target
  let mut steps := 0
  while cur != start && steps < 60 do
    steps := steps + 1
    match parents.find? (fun p => p.1 == cur) with
    | some (_, par) =>
      path := path.push par
      cur := par
    | none => break
  return path.reverse

/-- Приёмка клетки одной строкой `TENSOR_JSON {…}`. -/
def tensorReport (thm row ns : Name) (forbidden : Array Name) : CommandElabM Unit := do
  let env ← getEnv
  match env.find? thm with
  | none =>
    let j := Json.mkObj [("thm", toJson thm.toString), ("error", toJson "no such theorem")]
    logInfo m!"TENSOR_JSON {j.compress}"
  | some ci =>
    let stmtOk := ci.type.isConstOf row
    let axs ← collectAxioms thm
    let (locals, exts) := cellRefs env ns thm
    let (clos, parents) := depClosure env thm
    let hits := forbidden.filter fun f => clos.contains f
    let missing := forbidden.filter fun f => !env.contains f
    let paths : Array Json := hits.map fun f =>
      toJson ((pathTo parents thm f).map (·.toString))
    let mut direct : Array Json := #[]
    for n in exts do
      let m ← moduleOfM n
      direct := direct.push (Json.mkObj [("c", toJson n.toString), ("m", toJson m.toString)])
    let j := Json.mkObj [
      ("thm", toJson thm.toString),
      ("row", toJson row.toString),
      ("statement_ok", toJson stmtOk),
      ("axioms", toJson (axs.map (·.toString))),
      ("forbidden_hits", toJson (hits.map (·.toString))),
      ("forbidden_paths", Json.arr paths),
      ("forbidden_missing", toJson (missing.map (·.toString))),
      ("closure_size", toJson clos.toList.length),
      ("locals", toJson (locals.map (·.toString))),
      ("module_variant", toJson moduleOfVariant),
      ("direct", Json.arr direct)]
    logInfo m!"TENSOR_JSON {j.compress}"

end TensorCheck
