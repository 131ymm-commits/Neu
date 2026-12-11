import Lean

/-!
# ТЕНЗОР: модуль, где объявлена константа (вариант C)

Вариантов четыре: устройство `ModuleIdx` в ядре Lean менялось, а проверить версию API можно
только на раннере. `gha_par/tensor_probe.sh` собирает варианты по очереди, первый собравшийся
идёт в работу; его имя попадает в отчёт каждой клетки (`module_variant`).
-/

open Lean Elab Command

namespace TensorCheck

def moduleOfVariant : String := "C: getModuleIdxFor? + allImportedModuleNames[idx.toNat]!"

/-- Модуль, где объявлена константа; `_this_file` — объявлена в проверяемом файле. -/
def moduleOfM (n : Name) : CommandElabM Name := do
  let env ← getEnv
  match env.getModuleIdxFor? n with
  | some idx => pure env.allImportedModuleNames[idx.toNat]!
  | none => pure `_this_file

end TensorCheck
