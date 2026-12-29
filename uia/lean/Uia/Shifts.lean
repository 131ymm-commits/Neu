/-!
# Сдвиги: на каких шагах данные похожи на себя

Архив сам находит вид данных — таблицу, картинку, числа — по одному признаку: на каком сдвиге байты чаще совпадают сами
с собой. Число несовпадений ведёт себя как длина на группе сдвигов: у суммы шагов оно не больше суммы. Поэтому кратные
шаги повторяют основной, перебирать их незачем, а два хороших шага — сосед и строка — порождают целую решётку.
Предсказание по решётке — это два вычитания подряд, в любом порядке.
-/
namespace Uia

/-- Сколько номеров меньше `n` обладают свойством `p`. -/
def count (p : Nat → Bool) : Nat → Nat
  | 0 => 0
  | n + 1 => count p n + (p n).toNat

theorem count_mono (p : Nat → Bool) {m n : Nat} (h : m ≤ n) : count p m ≤ count p n := by
  induction n with
  | zero => simp [Nat.le_zero.mp h]
  | succ n ih =>
      rcases Nat.lt_or_ge m (n + 1) with h' | h'
      · exact Nat.le_trans (ih (by omega)) (by simp [count])
      · have : m = n + 1 := by omega
        subst this; exact Nat.le_refl _

theorem count_shift (p : Nat → Bool) (a m : Nat) : count p a + count (fun i => p (a + i)) m = count p (a + m) := by
  induction m with
  | zero => rfl
  | succ m ih => show _ + (count _ m + (p (a + m)).toNat) = count p (a + m) + (p (a + m)).toNat; omega

theorem count_or {p q r : Nat → Bool} {m : Nat} (h : ∀ i, i < m → r i = true → p i = true ∨ q i = true) :
    count r m ≤ count p m + count q m := by
  induction m with
  | zero => simp [count]
  | succ m ih =>
      have ih := ih fun i hi => h i (by omega)
      have now : (r m).toNat ≤ (p m).toNat + (q m).toNat := by
        have := h m (by omega)
        cases hr : r m <;> cases hp : p m <;> cases hq : q m <;> simp_all
      simp only [count]; omega

variable {X : Type} [DecidableEq X]

/-- Длина сдвига `a` для данных `x` длины `n`: сколько букв не совпало с буквой через `a`. -/
def miss (x : Nat → X) (n a : Nat) : Nat := count (fun i => decide (x i ≠ x (i + a))) (n - a)

theorem miss_zero (x : Nat → X) (n : Nat) : miss x n 0 = 0 := by
  have : ∀ m, count (fun i => decide (x i ≠ x (i + 0))) m = 0 := fun m => by
    induction m with
    | zero => rfl
    | succ m ih => rw [count, ih]; simp
  exact this _

/-- **Неравенство треугольника.** Хорошие сдвиги складываются в хорошие. -/
theorem miss_add (x : Nat → X) (n a b : Nat) : miss x n (a + b) ≤ miss x n a + miss x n b := by
  have first : count (fun i => decide (x i ≠ x (i + a))) (n - (a + b)) ≤ miss x n a := count_mono _ (by omega)
  have second : count (fun i => decide (x (a + i) ≠ x (a + i + b))) (n - (a + b)) ≤ miss x n b := by
    by_cases h : a + b ≤ n
    · have := count_shift (fun i => decide (x i ≠ x (i + b))) a (n - (a + b))
      have e : a + (n - (a + b)) = n - b := by omega
      rw [e] at this
      simp only [miss]; omega
    · have : n - (a + b) = 0 := by omega
      simp [this, count]
  refine Nat.le_trans (count_or fun i _ h => ?_) (Nat.add_le_add first second)
  simp only [decide_eq_true_eq] at h ⊢
  by_cases hi : x i = x (i + a)
  · right; rw [Nat.add_comm a i, ← hi, Nat.add_assoc]; exact h
  · exact Or.inl hi

/-- Шаг, кратный хорошему, хуже него самое большее во столько же раз. -/
theorem miss_mul (x : Nat → X) (n a k : Nat) : miss x n (k * a) ≤ k * miss x n a := by
  induction k with
  | zero => simp [miss_zero]
  | succ k ih => rw [Nat.succ_mul, Nat.succ_mul]; exact Nat.le_trans (miss_add x n (k * a) a) (by omega)

/-! ## Разность по шагу -/
section
omit [DecidableEq X]

/-- Буква через `a` назад; до начала — ноль. -/
def past (x : Nat → Int) (i a : Nat) : Int := if a ≤ i then x (i - a) else 0

/-- Отличие от буквы через `a` назад. -/
def minus (a : Nat) (x : Nat → Int) (i : Nat) : Int := x i - past x i a

/-- **Решётка.** Два вычитания подряд — то же, что одно отличие от предсказания «сосед плюс строка минус угол»,
которым пользуется код; порядок вычитаний не важен. -/
theorem minus_twice (a b : Nat) (x : Nat → Int) (i : Nat) :
    minus a (minus b x) i = x i - (past x i a + past x i b - past x i (a + b)) := by
  unfold minus past
  by_cases ha : a ≤ i <;> by_cases hb : b ≤ i <;> by_cases hab : a + b ≤ i
  all_goals simp only [ha, hb, hab, ite_true, ite_false]
  all_goals first
    | omega
    | (have h : b ≤ i - a := by omega
       have e : i - a - b = i - (a + b) := by omega
       simp only [h, ite_true, e]; omega)
    | (have h : ¬ b ≤ i - a := by omega
       simp only [h, ite_false]; omega)

theorem minus_comm (a b : Nat) (x : Nat → Int) : minus a (minus b x) = minus b (minus a x) := by
  funext i
  rw [minus_twice, minus_twice, Nat.add_comm b a]
  omega
end

/-- **Зачем считать совпадения.** Ненулевых отличий по шагу `a` ровно столько, сколько несовпадений на этом сдвиге,
плюс ненулевые буквы до начала шага: длина сдвига и есть то, что останется сжимать. -/
theorem left_over (x : Nat → Int) (n a : Nat) (h : a ≤ n) :
    count (fun i => decide (minus a x i ≠ 0)) n = count (fun i => decide (x i ≠ 0)) a + miss x n a := by
  have e := count_shift (fun i => decide (minus a x i ≠ 0)) a (n - a)
  rw [Nat.add_sub_cancel' h] at e
  rw [← e]
  have same : ∀ (p q : Nat → Bool) m, (∀ i, i < m → p i = q i) → count p m = count q m := fun p q m h => by
    induction m with
    | zero => rfl
    | succ m ih => simp only [count, ih fun i hi => h i (by omega), h m (by omega)]
  congr 1
  · refine same _ _ _ fun i hi => ?_
    have : ¬ a ≤ i := by omega
    simp [minus, past, this]
  · refine same _ _ _ fun i _ => ?_
    have h1 : a ≤ a + i := by omega
    have h2 : a + i - a = i := by omega
    simp only [minus, past, h1, h2, ite_true, Nat.add_comm i a]
    exact decide_eq_decide.mpr ⟨fun h e => h (by omega), fun h e => h (by omega)⟩

end Uia
