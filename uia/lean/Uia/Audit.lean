import Uia

/-! На что опираются главные теоремы. Дозволены только обычные основания Lean: `propext`, `Quot.sound`,
`Classical.choice`. Появится `sorryAx` или что-то своё — проверка обязана упасть (`uia/check.sh`). -/

#print axioms Uia.run_sound
#print axioms Uia.crash_sound
#print axioms Uia.plain_sound
#print axioms Uia.restore_differ
#print axioms Uia.early_restore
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
#print axioms Uia.pieces_first
#print axioms Uia.no_wait
#print axioms Uia.cells_free
#print axioms Uia.wish_is_ask
#print axioms Uia.shelf_sound
#print axioms Uia.leaning_matters
#print axioms Uia.miss_add
#print axioms Uia.miss_mul
#print axioms Uia.minus_twice
#print axioms Uia.minus_comm
#print axioms Uia.left_over
#print axioms Uia.Price.wallet_three
#print axioms Uia.Price.three_is_best
#print axioms Uia.Price.wallet_is_rule
#print axioms Uia.Price.earned
#print axioms Uia.Desk.chapter_cost
#print axioms Uia.Desk.chapter_once
#print axioms Uia.Desk.chapters_sum
#print axioms Uia.Desk.nobody_less
#print axioms Uia.Desk.chapters_best
