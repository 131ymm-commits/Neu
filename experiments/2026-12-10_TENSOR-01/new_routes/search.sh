#!/bin/bash
# ТЕНЗОР-01, PREREG §4 «Новые способы»: есть ли довод принятой клетки (маршрут не mathlib) в Archive mathlib (fc4f59e5)
# и в FormalBook (7df264a4). Поиск по исходникам после заморозки; вывод — список файлов и строк с совпадениями.
# Итог — «есть в … / не нашёл», а не «новое»: совпадение слова не значит тот же довод, каждое попадание читается.
ML=/home/user/leanprover-community/mathlib4
FB=/home/user/mo271/formalbook
q() { # клетка, регулярное выражение (ERE, без учёта регистра)
  echo "=== $1 :: $2"
  echo "--- Archive"; git -C "$ML" grep -n -i -E "$2" fc4f59e577feb1a4956671bc04ac18aaaf8cd842 -- 'Archive/*.lean' | sed 's/^[0-9a-f]*://' | head -8
  echo "--- FormalBook"; git -C "$FB" grep -n -i -E "$2" 7df264a4d5e57f9036acdf85f7a2702b3ad82a06 -- 'FormalBook/*.lean' 'FormalBook/**/*.lean' | sed 's/^[0-9a-f]*://' | head -8
}
q S1 'sqrt.?2|sqrt_two|irrational'
q S2 'tennenbaum|2 \* b - a|2 \* n - m'
q S3 'rational.?root|isInteger_of_is_root_of_monic|num_dvd_of_is_root'
q S4 'sqrt.?2 - 1|√2 - 1'
q F2F3 'dvd_choose_self|add_pow_char|frobenius'
q F4 'necklace|card_modEq_card_fixedPoints|fixedPoints'
q F5 'ivory|mulLeft|prod_equiv|rearrang'
q W2 'exists_generator'
q W3W1 'wilson|prod_X_sub_C|X_pow_card_sub'
q T2 'thue|exists_ne_map_eq_of_card_lt|pigeonhole'
q T4 'minkowski|exists_ne_zero_mem_lattice|ZSpan|zlattice'
q C2C3C4C5 'chinese|chineseRemainder|pow_totient|bijective_iff_injective_and_card'
q A2A3A4 'fundamental theorem of algebra|isAlgClosed|exists_root|exists_forall_norm_le|open.?mapping|max.?modulus|minimum modulus|isMaxOn_norm'
q V2V3V4 'vandermonde|add_choose|powersetCard|iteratedDeriv'
