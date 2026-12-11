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
* `direct` — прямые опоры объявлений клетки (имена с префиксом `ns`), модуль и вид каждой
  (`k`: thm, def, inst, proj, class, …). Значения неиспользуемых `have` и `let`, аргументы
  β-редексов с неиспользуемой переменной и поля конструктора, выброшенные проекцией, не
  считаются: в доказательстве они не работают.

Область клетки по модулям считает раннер (`run_cells.py`): здесь только факты из ядра.
-/

open Lean Elab Command

namespace TensorCheck

/-- Проекция структуры, применённая к конструктору той же структуры, — выбранное поле:
`And.right (And.intro a b)` ⇒ `b`. Иначе `none`. Нужна, чтобы украшение, выброшенное
проекцией, не считалось опорой (контроль C3b пробы). -/
def projCtorReduce? (env : Environment) (e : Expr) : Option Expr := do
  let .const fn _ := e.getAppFn | none
  let info ← env.getProjectionFnInfo? fn
  let args := e.getAppArgs
  guard (args.size > info.numParams)
  let s := args[info.numParams]!.consumeMData
  let .const c _ := s.getAppFn | none
  guard (c == info.ctorName)
  let sargs := s.getAppArgs
  let k := info.numParams + info.i
  guard (k < sargs.size)
  some (mkAppN sargs[k]! (args.extract (info.numParams + 1) args.size))

/-- `Expr.proj` от конструктора — выбранное поле. Иначе `none`. -/
def rawProjReduce? (env : Environment) (idx : Nat) (s : Expr) : Option Expr := do
  let s := s.consumeMData
  let .const c _ := s.getAppFn | none
  let some (.ctorInfo cv) := env.find? c | none
  let sargs := s.getAppArgs
  let k := cv.numParams + idx
  guard (k < sargs.size)
  some sargs[k]!

/-- Константы, на которые выражение опирается. Неиспользуемые `have`/`let`, β-редексы
с неиспользуемой переменной и поля конструктора, выброшенные проекцией, не считаются. -/
partial def usedConsts (env : Environment) (e : Expr) (acc : NameSet) : NameSet :=
  match e with
  | .const n _ => acc.insert n
  | .app f a =>
    if let some r := projCtorReduce? env e then
      usedConsts env r acc
    else if e.isAppOfArity `letFun 4 then
      let args := e.getAppArgs
      match args[3]! with
      | .lam _ t b _ =>
        if b.hasLooseBVar 0 then
          usedConsts env b (usedConsts env t (usedConsts env args[2]! acc))
        else
          usedConsts env b acc
      | g => usedConsts env g (usedConsts env args[2]! acc)
    else
      match f with
      | .lam _ t b _ =>
        if b.hasLooseBVar 0 then
          usedConsts env b (usedConsts env t (usedConsts env a acc))
        else
          usedConsts env b acc
      | _ => usedConsts env f (usedConsts env a acc)
  | .lam _ t b _ => usedConsts env b (usedConsts env t acc)
  | .forallE _ t b _ => usedConsts env b (usedConsts env t acc)
  | .letE _ t v b _ =>
    if b.hasLooseBVar 0 then
      usedConsts env b (usedConsts env v (usedConsts env t acc))
    else
      usedConsts env b acc
  | .mdata _ b => usedConsts env b acc
  | .proj _ idx b =>
    match rawProjReduce? env idx b with
    | some r => usedConsts env r acc
    | none => usedConsts env b acc
  | _ => acc

/-- Вид константы для фильтра служебных опор: экземпляр, проекция, класс — их вставляет
элаборатор; теорема, определение и т. д. -/
def kindOf (env : Environment) (n : Name) : String :=
  if Lean.Meta.isInstanceCore env n then "inst"
  else if env.isProjectionFn n then "proj"
  else if isClass env n then "class"
  else match env.find? n with
    | some (.thmInfo _) => "thm"
    | some (.defnInfo _) => "def"
    | some (.inductInfo _) => "ind"
    | some (.ctorInfo _) => "ctor"
    | some (.recInfo _) => "rec"
    | some (.axiomInfo _) => "axiom"
    | some (.opaqueInfo _) => "opaque"
    | some (.quotInfo _) => "quot"
    | none => "none"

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
          | some v => usedConsts env v {}
          | none => {}
        let deps := usedConsts env ci.type vs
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
      direct := direct.push (Json.mkObj [("c", toJson n.toString), ("m", toJson m.toString),
        ("k", toJson (kindOf env n))])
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
