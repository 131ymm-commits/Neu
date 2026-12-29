import Mathlib

/-!
# Слои: ступень хранения — это подгруппа

Содержимое — функция `x : P → A` (место → буква). Упаковки заданы разбиением `c : P → B`: буквы с одним
значением `c` лежат в одной упаковке и достаются только вместе.

Обратимые преобразования содержимого, которые и туда, и обратно не выходят из своей упаковки, образуют
группу — *слой* разбиения. Чем крупнее упаковки, тем больше слой: слои вложены, как в луковице. Отсюда:
* `read_block` — чтобы прочитать букву, хватает её одной упаковки, сколько бы преобразований ни сложили;
* `level_mul_le`, `level_inv` — ступень сочетания не выше худшей из ступеней, у обратного она та же.
-/

namespace Uia

open Equiv

variable {P A B D : Type*}

/-- `f` не выходит из упаковки: что получится в упаковке, зависит только от того, что в ней лежало. -/
def Within (c : P → B) (f : (P → A) → (P → A)) : Prop :=
  ∀ b x y, (∀ p, c p = b → x p = y p) → ∀ p, c p = b → f x p = f y p

theorem Within.comp {c : P → B} {f g : (P → A) → (P → A)} (hf : Within c f) (hg : Within c g) :
    Within c (f ∘ g) :=
  fun b x y h => hf b _ _ (hg b x y h)

/-- Слой разбиения `c`. -/
def layer (A : Type*) (c : P → B) : Subgroup (Perm (P → A)) where
  carrier := {g | Within c g ∧ Within c g.symm}
  one_mem' := ⟨fun _ _ _ h => h, fun _ _ _ h => h⟩
  mul_mem' := fun {f g} hf hg => ⟨hf.1.comp hg.1, hg.2.comp hf.2⟩
  inv_mem' := fun {_} hg => ⟨hg.2, hg.1⟩

/-- Слои вложены: упаковки `d` крупнее упаковок `c` — слой `d` больше. -/
theorem layer_mono {c : P → B} {d : P → D} (h : ∀ p q, c p = c q → d p = d q) :
    layer A c ≤ layer A d := by
  have key : ∀ f : (P → A) → (P → A), Within c f → Within d f := fun f hf b x y hxy p hp =>
    hf (c p) x y (fun q hq => hxy q ((h q p hq).trans hp)) p rfl
  exact fun g hg => ⟨key _ hg.1, key _ hg.2⟩

/-- **Чтение.** Лежит `y = g x`, `g` — сочетание любого числа преобразований слоя. Если из хранилища достали
только упаковку буквы `p` (`z` совпадает с `y` на ней, дальше что угодно), буква прочтётся верно. -/
theorem read_block {c : P → B} (gs : List (Perm (P → A))) (hg : ∀ g ∈ gs, g ∈ layer A c)
    (x z : P → A) (p : P) (hz : ∀ q, c q = c p → z q = gs.prod x q) : gs.prod.symm z p = x p := by
  have h : gs.prod ∈ layer A c := Subgroup.list_prod_mem _ hg
  have := h.2 (c p) z (gs.prod x) hz p rfl
  simpa using this

/-- Преобразование, которое в каждой упаковке делает своё, лежит в слое. Так архив их и строит. -/
theorem blockwise_mem {c : P → B} (t : ∀ b, Perm ({p // c p = b} → A)) :
    ∃ g ∈ layer A c, ∀ x p, g x p = t (c p) (fun q => x q) ⟨p, rfl⟩ := by
  let e : (P → A) ≃ (∀ b, {p // c p = b} → A) :=
    { toFun := fun x b q => x q
      invFun := fun y p => y (c p) ⟨p, rfl⟩
      left_inv := fun x => rfl
      right_inv := fun y => by
        funext b q
        obtain ⟨q, rfl⟩ := q
        rfl }
  let g : Perm (P → A) := (e.trans (Equiv.piCongrRight t)).trans e.symm
  have hb : ∀ (t : ∀ b, Perm ({p // c p = b} → A)) (b : B) (x y : P → A), (∀ p, c p = b → x p = y p) →
      ∀ p, c p = b → t (c p) (fun q => x q) ⟨p, rfl⟩ = t (c p) (fun q => y q) ⟨p, rfl⟩ := by
    intro t b x y h p hp
    subst hp
    exact congrArg (fun f => t (c p) f ⟨p, rfl⟩) (funext fun q => h q q.2)
  exact ⟨g, ⟨fun b x y h p hp => hb t b x y h p hp, fun b x y h p hp => hb (fun b => (t b).symm) b x y h p hp⟩,
    fun x p => rfl⟩

section Level

variable {β : ℕ → Type*} (c : ∀ k, P → β k)

/-- Ступень преобразования — самый мелкий слой, где оно помещается (`⊤` — ни в каком). -/
noncomputable def level (g : Perm (P → A)) : ℕ∞ := ⨅ k ∈ {k : ℕ | g ∈ layer A (c k)}, (k : ℕ∞)

variable {c}

/-- Шары вокруг «ничего не менять» — это сами слои. -/
theorem level_le_iff (nested : ∀ k p q, c k p = c k q → c (k + 1) p = c (k + 1) q)
    (g : Perm (P → A)) (k : ℕ) : level c g ≤ k ↔ g ∈ layer A (c k) := by
  have mono : ∀ m n, m ≤ n → layer A (c m) ≤ layer A (c n) := by
    intro m n h
    induction n, h using Nat.le_induction with
    | base => exact le_rfl
    | succ n _ ih => exact ih.trans (layer_mono (nested n))
  constructor
  · intro h
    by_contra hk
    have : ((k + 1 : ℕ) : ℕ∞) ≤ level c g := by
      refine le_iInf₂ fun m hm => ?_
      have : k + 1 ≤ m := by
        by_contra hlt
        exact hk (mono m k (by omega) hm)
      exact_mod_cast this
    have h2 := this.trans h
    have : k + 1 ≤ k := by exact_mod_cast h2
    omega
  · intro h
    exact iInf₂_le k h

/-- **Ступени складываются по худшей**, а не суммой: лишнее преобразование того же слоя ждать не заставляет.
Это и есть «неархимедово» неравенство: слои — шары, расстояние между преобразованиями — ультраметрика. -/
theorem level_mul_le (nested : ∀ k p q, c k p = c k q → c (k + 1) p = c (k + 1) q)
    (g h : Perm (P → A)) : level c (g * h) ≤ max (level c g) (level c h) := by
  rcases eq_or_ne (max (level c g) (level c h)) ⊤ with e | e
  · rw [e]; exact le_top
  · obtain ⟨k, hk⟩ := ENat.ne_top_iff_exists.mp e
    rw [← hk, level_le_iff nested]
    exact (layer A (c k)).mul_mem ((level_le_iff nested g k).mp ((le_max_left _ _).trans_eq hk.symm))
      ((level_le_iff nested h k).mp ((le_max_right _ _).trans_eq hk.symm))

theorem level_inv (g : Perm (P → A)) : level c g⁻¹ = level c g := by
  simp only [level, Set.mem_setOf_eq, inv_mem_iff]

end Level

end Uia
