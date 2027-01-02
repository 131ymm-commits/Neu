import Tensor

/-! TENSOR
row: FermatLittle
plan: F1
domain: fields
ns: Tensor.Probe.RFermatLittle
thm: Tensor.Probe.RFermatLittle.cell
expect: forbidden
role: контроль строки: вывод формулировки из теоремы mathlib (ZMod.pow_card) — формулировка верна, опора поймана
-/

namespace Tensor.Probe.RFermatLittle

theorem cell : Tensor.Rows.FermatLittle := by
  intro p a hp
  haveI := Fact.mk hp
  rw [← ZMod.natCast_eq_natCast_iff]
  push_cast
  exact ZMod.pow_card _

end Tensor.Probe.RFermatLittle
