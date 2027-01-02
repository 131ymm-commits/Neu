import Tensor

/-! TENSOR
row: Wilson
plan: W1
domain: fields
ns: Tensor.Probe.RWilson
thm: Tensor.Probe.RWilson.cell
expect: forbidden
role: контроль строки: вывод формулировки из теоремы mathlib (ZMod.wilsons_lemma) — формулировка верна, опора поймана
-/

namespace Tensor.Probe.RWilson

theorem cell : Tensor.Rows.Wilson := by
  intro p hp
  haveI := Fact.mk hp
  rw [← ZMod.natCast_eq_zero_iff]
  push_cast
  first
    | (rw [ZMod.wilsons_lemma]; ring)
    | simp [ZMod.wilsons_lemma]

end Tensor.Probe.RWilson
