import Mathlib
import Tensor.Rows

/-!
ТЕНЗОР-01, попытка 8 (пилот до PREREG): поиск, раунд 2. В попытке 7 образцы для Wilson дали ошибку
типа (моя запись приведения), три образца упёрлись в предел maxHeartbeats. Здесь — исправленные образцы
и больший предел. Вывод — gha_out/tensor_probe/search2.txt.
-/

set_option maxHeartbeats 2000000

-- Wilson
#find (↑(Nat.factorial _) : ZMod _) = _
#find (↑(Nat.factorial _) : ℤ) ≡ _ [ZMOD _]
#find Nat.factorial _ ≡ _ [MOD _]
#find _ ∣ Nat.factorial _ + 1

-- FermatLittle
#find ∀ a : ZMod _, a ^ _ = a
#find (_ : ZMod _) ^ (_ - 1) = 1

-- FTA
#find ∃ z : ℂ, Polynomial.eval z _ = 0
#find ∃ z : ℂ, Polynomial.aeval z _ = 0
#find IsAlgClosed _

-- Sqrt2
#find IsSquare (_ : ℚ) ↔ _
#find Irrational (√_)
#find ¬ ∃ q : ℚ, q * q = _

-- CRT
#find ∃ k : ℕ, k % _ = _ ∧ k % _ = _
#find Function.Surjective (fun x : ZMod (_ * _) => ((x.cast : ZMod _), (x.cast : ZMod _)))

-- Vandermonde
#find (_ + _).choose _ = ∑ ij ∈ Finset.HasAntidiagonal.antidiagonal _, _
