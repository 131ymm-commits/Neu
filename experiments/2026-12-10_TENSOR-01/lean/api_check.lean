import Tensor

/-! Проверка имён API, на которые опираются приёмщик и клетки пробы. Каждая строка —
отдельная команда: ошибка одной не мешает остальным. Вывод — в gha_out/tensor_probe/. -/

open Lean

#print Lean.ModuleIdx
#check @Lean.findModuleOf?
#check @Lean.Environment.getModuleIdxFor?
#check @Lean.Environment.allImportedModuleNames
#check @Lean.collectAxioms
#check @Lean.Expr.getUsedConstants
#check @Lean.ConstantInfo.value?

-- строка InfPrimes: запрещённые и возможные усиления
#check @Nat.exists_infinite_primes
#check @Nat.not_bddAbove_setOf_prime
#check @Nat.infinite_setOf_prime
#check @Nat.exists_prime_lt_and_le_two_mul
#check @Nat.bertrand
#check @Nat.frequently_atTop_modEq_one
#check @Nat.exists_prime_gt_modEq_one
#check @Nat.setOf_prime_and_eq_mod_infinite
#check @Nat.forall_exists_prime_gt_and_eq_mod
#check @Nat.Primes.not_summable_one_div
#check @not_summable_one_div_on_primes
#check @Nat.Primes.summable_rpow
#check @Nat.primeCounting
#check @Nat.nth_prime_zero_eq_two
#check @Nat.infinite_setOf_prime_modEq_one
#check @Nat.not_bddAbove_setOfPred_prime
#check @Nat.infinite_setOfPred_prime
#check @Nat.infinite_setOfPred_prime_modEq_one
#check @Nat.Primes.infinite
#check (inferInstance : Infinite Nat.Primes)
#check @Nat.nth_mem_of_infinite
#check @Nat.exists_prime_ge_modEq_one
#check @Nat.primeCounting_lt_self
#check @Nat.exists_prime_and_dvd

-- клетки пробы
#check @Nat.fermatNumber
#check @Nat.three_le_fermatNumber
#check @Nat.coprime_fermatNumber_fermatNumber
#check @ZMod.card_units
#check @orderOf_dvd_card
#check @orderOf_dvd_natCard
#check @orderOf_dvd_of_pow_eq_one
#check @orderOf_eq_one_iff
#check @Units.mk0
#check @Units.val_mk0
#check @Fintype.card_le_of_injective
#check @Nat.minFac_prime
#check @Nat.dvd_factorial
#check @Nat.dvd_add_right
#check @Nat.dvd_sub'
#check @Nat.pow_le_pow_right
#check @CharP.cast_eq_zero_iff
#check @Set.Infinite.exists_gt

-- кандидаты для клеток других областей (строка InfPrimes)
#check @isOpen_univ
#check @Nat.card_eq_fintype_card
#check @riemannZeta
#check @Polynomial.exists_prime_dvd
#check @Nat.Prime.eq_one_of_self_dvd
#check @Nat.centralBinom
#check @Nat.factorization
#check @Real.tendsto_sum_range_one_div_nat_succ_atTop
#check @Real.not_summable_one_div_natCast
