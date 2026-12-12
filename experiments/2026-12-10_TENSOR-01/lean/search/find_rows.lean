import Mathlib
import Tensor.Rows

/-!
ТЕНЗОР-01, попытка 7 (пилот до PREREG): поиск лемм mathlib, которые закрывают строку в обход списков
запрещённого (`rows.json`). `#find` — образец заключения, не больше 20 находок на образец (Mathlib/Tactic/Find.lean);
`exact?` — по строке после `intro`. Находка вне списка — кандидат в список до PREREG (решение — по чтению леммы).
Это не клетки: run_cells.py этот файл не видит; вывод — gha_out/tensor_probe/search.txt.
-/

-- Sqrt2
#find Irrational (Real.sqrt _)
#find ¬ IsSquare (_ : ℚ)

-- FermatLittle
#find _ ^ _ ≡ _ [MOD _]
#find (_ : ℤ) ^ _ ≡ _ [ZMOD _]
#find ∀ a : ZMod _, a ^ _ = a
#find (_ : ZMod _) ^ (_ - 1) = 1

-- Wilson
#find _ ∣ Nat.factorial _ + 1
#find ((Nat.factorial _ : ℕ) : ZMod _) = _

-- TwoSquares
#find ∃ a b : ℕ, a ^ 2 + b ^ 2 = _
#find ∃ a b : ℤ, a ^ 2 + b ^ 2 = _
#find ∃ a b : ℕ, _ = a ^ 2 + b ^ 2
#find ∃ a b : ℕ, a * a + b * b = _

-- CRT
#find ∃ x : ℕ, x ≡ _ [MOD _] ∧ x ≡ _ [MOD _]
#find { k : ℕ // k ≡ _ [MOD _] ∧ k ≡ _ [MOD _] }
#find ∃ x : ℤ, x ≡ _ [ZMOD _] ∧ x ≡ _ [ZMOD _]
#find ZMod (_ * _) ≃+* ZMod _ × ZMod _

-- FTA
#find ∃ z : ℂ, Polynomial.IsRoot _ z
#find IsAlgClosed ℂ
#find ∃ z : ℂ, Polynomial.eval z _ = 0

-- Vandermonde
#find Nat.choose (_ + _) _ = _

-- InfPrimes (пилотная строка)
#find ∃ p, _ ≤ p ∧ Nat.Prime p

-- exact? по каждой строке после intro
example : Tensor.Rows.Sqrt2 := by intro a b h; exact?
example : Tensor.Rows.FermatLittle := by intro p a hp; exact?
example : Tensor.Rows.Wilson := by intro p hp; exact?
example : Tensor.Rows.TwoSquares := by intro p hp h; exact?
example : Tensor.Rows.CRT := by intro m n a b h; exact?
example : Tensor.Rows.FTA := by intro f hf; exact?
example : Tensor.Rows.Vandermonde := by intro m n k; exact?
example : Tensor.Rows.InfPrimes := by intro n; exact?
