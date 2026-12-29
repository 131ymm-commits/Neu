import Uia

/-! На что опираются главные теоремы. Дозволены только обычные основания Lean: `propext`, `Quot.sound`,
`Classical.choice`. Появится `sorryAx` или что-то своё — проверка обязана упасть (`uia/check.sh`). -/

#print axioms Uia.run_sound
#print axioms Uia.crash_sound
#print axioms Uia.plain_sound
#print axioms Uia.restore_differ
#print axioms Uia.bytes_restore
#print axioms Uia.rule_two
#print axioms Uia.rule_down
#print axioms Uia.rule_path
#print axioms Uia.best_le_path
#print axioms Uia.rule_two_path
#print axioms Uia.life_two
#print axioms Uia.no_better
#print axioms Uia.heat_mono
#print axioms Uia.wait_eq
#print axioms Uia.order_best
#print axioms Uia.no_wait
