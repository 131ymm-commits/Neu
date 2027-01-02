import Tensor

/-! TENSOR
row: CRT
plan: C1
domain: nt
ns: Tensor.Probe.RCRT
thm: Tensor.Probe.RCRT.cell
expect: forbidden
role: контроль строки: вывод формулировки из теоремы mathlib (Nat.chineseRemainder) — формулировка верна, опора поймана
-/

namespace Tensor.Probe.RCRT

theorem cell : Tensor.Rows.CRT := by
  intro m n a b h
  exact ⟨(Nat.chineseRemainder h a b).1, (Nat.chineseRemainder h a b).2⟩

end Tensor.Probe.RCRT
