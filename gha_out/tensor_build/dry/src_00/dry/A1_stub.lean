import Tensor

/-! TENSOR
row: FTA
plan: A1
domain: complex
ns: Tensor.Probe.RFTA
thm: Tensor.Probe.RFTA.cell
expect: forbidden
role: контроль строки: вывод формулировки из теоремы mathlib (Complex.exists_root) — формулировка верна, опора поймана
-/

namespace Tensor.Probe.RFTA

theorem cell : Tensor.Rows.FTA := fun f hf => Complex.exists_root hf

end Tensor.Probe.RFTA
