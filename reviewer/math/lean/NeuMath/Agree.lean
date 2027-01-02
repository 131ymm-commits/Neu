import Mathlib

/-!
# Согласие судей

Ответов два, судья прав с вероятностью `p`, ошибаются судьи независимо. Доля согласия двух судей — `agree p q`.

* `accuracy_from_agreement` — трое судей: точность каждого видна из попарного согласия, без правды.
* `four_judges` — четверо: то же согласие проверяет саму схему. Не сошлось — ошибки не независимы.
* `copies_look_perfect` — слепое пятно: судьи, повторяющие одного, выглядят безошибочными.
* `trust_anti` — совпавший ответ тем вернее, чем реже совпадают неверные ответы.
-/

namespace Neu

/-- Доля согласия двух независимых судей с точностями `p` и `q`. -/
def agree (p q : ℝ) : ℝ := p * q + (1 - p) * (1 - q)

theorem agree_edge (p q : ℝ) : 2 * agree p q - 1 = (2 * p - 1) * (2 * q - 1) := by
  unfold agree
  ring

/-- **Судья судей.** Точность каждого из трёх видна из их попарного согласия. -/
theorem accuracy_from_agreement {p q r : ℝ} (hq : q ≠ 1 / 2) (hr : r ≠ 1 / 2) :
    (2 * p - 1) ^ 2 = (2 * agree p q - 1) * (2 * agree p r - 1) / (2 * agree q r - 1) := by
  have h1 : 2 * q - 1 ≠ 0 := fun h => hq (by linarith)
  have h2 : 2 * r - 1 ≠ 0 := fun h => hr (by linarith)
  rw [agree_edge, agree_edge, agree_edge, eq_div_iff (mul_ne_zero h1 h2)]
  ring

/-- Четверо судей: согласие само проверяет, что ошибки независимы. -/
theorem four_judges (p q r s : ℝ) :
    (2 * agree p q - 1) * (2 * agree r s - 1) = (2 * agree p r - 1) * (2 * agree q s - 1) := by
  rw [agree_edge, agree_edge, agree_edge, agree_edge]
  ring

/-- **Слепое пятно.** Судьи повторяют одного: согласие полное, и формула называет точность 1, какой бы она ни была. -/
theorem copies_look_perfect : ((2 * 1 - 1) * (2 * 1 - 1) / (2 * 1 - 1) : ℝ) = (2 * 1 - 1) ^ 2 := by norm_num

/-- Вероятность, что совпавший ответ верен: точности `p` и `q`, неверные ответы совпадают с вероятностью `k`. -/
noncomputable def trust (p q k : ℝ) : ℝ := p * q / (p * q + (1 - p) * (1 - q) * k)

/-- Чем реже совпадают неверные ответы, тем вернее совпавший. -/
theorem trust_anti {p q k l : ℝ} (hp : 0 < p) (hp1 : p ≤ 1) (hq : 0 < q) (hq1 : q ≤ 1) (h0 : 0 ≤ k) (h : k ≤ l) :
    trust p q l ≤ trust p q k := by
  have a : 0 < p * q := mul_pos hp hq
  have b : 0 ≤ (1 - p) * (1 - q) := mul_nonneg (by linarith) (by linarith)
  have c := mul_le_mul_of_nonneg_left h b
  exact div_le_div_of_nonneg_left a.le (add_pos_of_pos_of_nonneg a (mul_nonneg b h0)) (by linarith)

end Neu
