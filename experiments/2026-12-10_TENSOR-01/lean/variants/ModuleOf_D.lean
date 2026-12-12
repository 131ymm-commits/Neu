import Lean

/-!
# ТЕНЗОР: модуль, где объявлена константа (вариант D)

Вариантов четыре: устройство `ModuleIdx` в ядре Lean менялось, а проверить версию API можно
только на раннере. `gha_par/tensor_probe.sh` собирает варианты по очереди, первый собравшийся
идёт в работу; его имя попадает в отчёт каждой клетки (`module_variant`).
-/

open Lean Elab Command

namespace TensorCheck

def moduleOfVariant : String := "D: без модулей"

/-- Модуль, где объявлена константа; `_this_file` — объявлена в проверяемом файле. -/
def moduleOfM (n : Name) : CommandElabM Name := do
  let env ← getEnv
  if env.contains n then pure `_unknown_module else pure `_this_file

end TensorCheck
