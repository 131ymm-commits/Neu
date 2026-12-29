import Mathlib

/-!
# Способ доступа — это двойной смежный класс

Раскладка `π : P ≃ Q` говорит, в какое место хранилища попала каждая буква программы. Программа читает
страницами (`c : P → I`), хранилище отдаёт упаковками (`d : Q → J`). Таблица `table c d π i j` считает,
сколько букв страницы `i` лежит в упаковке `j`.

* `table_eq_iff` — две раскладки дают одну таблицу ровно тогда, когда отличаются перестановками внутри страниц
  и внутри упаковок, то есть лежат в одном двойном смежном классе;
* `cost_iff` — поэтому **всякая** цена доступа, которой безразличен порядок внутри страницы и внутри упаковки,
  есть функция таблицы: ни машина, ни способ счёта значения не имеют. Уму остаётся выбирать таблицу, а порядок
  внутри упаковки он вправе подчинить одному сжатию;
* `touch_comp`, `hot_lower`, `hot_reached` — сколько упаковок придётся поднять.
-/

namespace Uia

open Equiv

variable {P Q R I J K : Type*}

/-- Перестановки, при которых каждая буква остаётся в своей странице (упаковке). -/
def keep (c : P → I) : Subgroup (Perm P) where
  carrier := {σ | ∀ p, c (σ p) = c p}
  one_mem' := fun _ => rfl
  mul_mem' := fun {σ τ} hσ hτ p => (hσ (τ p)).trans (hτ p)
  inv_mem' := fun {σ} hσ p => by simpa using (hσ (σ⁻¹ p)).symm

section Table

variable [Fintype P] [DecidableEq I] [DecidableEq J]

/-- Сколько букв страницы `i` лежит в упаковке `j`. -/
def table (c : P → I) (d : Q → J) (π : P ≃ Q) (i : I) (j : J) : ℕ :=
  Fintype.card {p // c p = i ∧ d (π p) = j}

/-- У двух функций одинаково много прообразов каждого значения — одна получается из другой перестановкой. -/
theorem exists_perm_of_card {T : Type*} [DecidableEq T] (f g : P → T)
    (h : ∀ t, Fintype.card {p // f p = t} = Fintype.card {p // g p = t}) : ∃ σ : Perm P, ∀ p, g (σ p) = f p := by
  let e : ∀ t, {p // f p = t} ≃ {p // g p = t} := fun t => Fintype.equivOfCardEq (h t)
  let σ : Perm P := (Equiv.sigmaFiberEquiv f).symm.trans ((Equiv.sigmaCongrRight e).trans (Equiv.sigmaFiberEquiv g))
  exact ⟨σ, fun p => (e (f p) ⟨p, rfl⟩).2⟩

/-- **Таблица — полный признак двойного смежного класса.** -/
theorem table_eq_iff (c : P → I) (d : Q → J) (π ρ : P ≃ Q) :
    table c d π = table c d ρ ↔ ∃ h ∈ keep c, ∃ k ∈ keep d, ∀ p, k (π (h p)) = ρ p := by
  constructor
  · intro e
    obtain ⟨σ, hσ⟩ := exists_perm_of_card (fun p => (c p, d (ρ p))) (fun p => (c p, d (π p))) (by
      rintro ⟨i, j⟩
      have h : Fintype.card {p // c p = i ∧ d (π p) = j} = Fintype.card {p // c p = i ∧ d (ρ p) = j} :=
        congrFun (congrFun e i) j
      calc Fintype.card {p // (c p, d (ρ p)) = (i, j)}
          = Fintype.card {p // c p = i ∧ d (ρ p) = j} :=
            Fintype.card_congr (Equiv.subtypeEquivRight fun p => Prod.mk_inj)
        _ = Fintype.card {p // c p = i ∧ d (π p) = j} := h.symm
        _ = Fintype.card {p // (c p, d (π p)) = (i, j)} :=
            Fintype.card_congr (Equiv.subtypeEquivRight fun p => Prod.mk_inj.symm))
    have h1 : ∀ p, c (σ p) = c p := fun p => congrArg Prod.fst (hσ p)
    have h2 : ∀ p, d (π (σ p)) = d (ρ p) := fun p => congrArg Prod.snd (hσ p)
    refine ⟨σ, h1, (π.symm.trans σ.symm).trans ρ, fun q => ?_, fun p => by simp⟩
    have := h2 (σ.symm (π.symm q))
    simpa using this.symm
  · rintro ⟨h, hh, k, hk, e⟩
    funext i j
    refine Fintype.card_congr ⟨fun p => ⟨h.symm p, ?_, ?_⟩, fun p => ⟨h p, ?_, ?_⟩, fun p => by simp, fun p => by simp⟩
    · have := hh (h.symm p); simp only [apply_symm_apply] at this; exact this.symm.trans p.2.1
    · rw [← e, apply_symm_apply]; exact (hk _).trans p.2.2
    · exact (hh p).trans p.2.1
    · have := p.2.2; rw [← e] at this; exact (hk _).symm.trans this

/-- **Всякая цена доступа есть функция таблицы**, если ей безразличен порядок внутри страницы и упаковки. -/
theorem cost_iff {V : Type*} (c : P → I) (d : Q → J) (F : (P ≃ Q) → V) :
    F.FactorsThrough (table c d) ↔ ∀ π, ∀ h ∈ keep c, ∀ k ∈ keep d, F ((h.trans π).trans k) = F π := by
  constructor
  · intro H π h hh k hk
    exact (H ((table_eq_iff c d _ _).mpr ⟨h, hh, k, hk, fun p => rfl⟩)).symm
  · intro H π ρ e
    obtain ⟨h, hh, k, hk, e⟩ := (table_eq_iff c d _ _).mp e
    rw [← H π h hh k hk]
    congr 1
    ext p
    exact e p

/-- То же на языке Mathlib, когда места программы и хранилища — одно множество. -/
theorem table_eq_iff_doubleCoset (c : P → I) (d : P → J) (π ρ : Perm P) :
    table c d π = table c d ρ ↔ ρ ∈ DoubleCoset.doubleCoset π (keep d : Set (Perm P)) (keep c) := by
  rw [table_eq_iff, DoubleCoset.mem_doubleCoset]
  constructor
  · rintro ⟨h, hh, k, hk, e⟩; exact ⟨k, hk, h, hh, by ext p; exact (e p).symm⟩
  · rintro ⟨k, hk, h, hh, e⟩; exact ⟨h, hh, k, hk, fun p => by rw [e]; rfl⟩

end Table

section Touch

variable [Fintype P] [Fintype Q] [Fintype R] [DecidableEq I] [DecidableEq J] [DecidableEq K]

/-- Упаковки, которые надо поднять ради страницы `i`. -/
def touch (c : P → I) (d : Q → J) (π : P ≃ Q) (i : I) : Finset J :=
  (Finset.univ.filter (fun p => c p = i)).image (fun p => d (π p))

omit [Fintype R] in
/-- Две раскладки подряд: поднимать не больше, чем поднимала бы вторая ради всего, что тронула первая. -/
theorem touch_comp (c : P → I) (d : Q → J) (e : R → K) (π : P ≃ Q) (ρ : Q ≃ R) (i : I) :
    touch c e (π.trans ρ) i ⊆ (touch c d π i).biUnion (touch d e ρ) := by
  intro k hk
  simp only [touch, Finset.mem_image, Finset.mem_filter, Finset.mem_univ, true_and, Finset.mem_biUnion] at hk ⊢
  obtain ⟨p, hp, rfl⟩ := hk
  exact ⟨d (π p), ⟨p, hp, rfl⟩, π p, rfl, rfl⟩

omit [Fintype R] in
/-- Поэтому размахи перемножаются: `a` упаковок на страницу и `b` на упаковку — не больше `a * b`. -/
theorem touch_card_comp (c : P → I) (d : Q → J) (e : R → K) (π : P ≃ Q) (ρ : Q ≃ R) (i : I) {a b : ℕ}
    (ha : (touch c d π i).card ≤ a) (hb : ∀ j, (touch d e ρ j).card ≤ b) :
    (touch c e (π.trans ρ) i).card ≤ a * b :=
  (Finset.card_le_card (touch_comp c d e π ρ i)).trans
    ((Finset.card_biUnion_le_card_mul _ _ b fun j _ => hb j).trans (Nat.mul_le_mul_right b ha))

omit [Fintype P] in
/-- Ниже не прыгнуть: `H` нужных букв при упаковках не больше `b` занимают не меньше `|H| / b` упаковок. -/
theorem hot_lower (d : Q → J) (π : P ≃ Q) (H : Finset P) {b : ℕ}
    (hb : ∀ j, (Finset.univ.filter (fun q => d q = j)).card ≤ b) :
    H.card ≤ b * (H.image (fun p => d (π p))).card := by
  refine Finset.card_le_mul_card_image _ b fun j _ => ?_
  refine le_trans ?_ (hb j)
  refine Finset.card_le_card_of_injOn π (fun p hp => ?_) π.injective.injOn
  simp only [Finset.coe_filter, Set.mem_ofPred_eq, Finset.mem_univ, true_and] at hp ⊢
  exact hp.2

end Touch

/-- А столько достижимо: есть раскладка, где нужное лежит подряд и занимает `⌈|H| / b⌉` упаковок. -/
theorem hot_reached {n b : ℕ} (hb : 0 < b) (H : Finset (Fin n)) :
    ∃ π : Perm (Fin n), (H.image (fun p => (π p : ℕ) / b)).card ≤ (H.card + b - 1) / b := by
  classical
  have hn : H.card ≤ n := by simpa using H.card_le_univ
  let e : {p // p ∈ H} ≃ {q : Fin n // (q : ℕ) < H.card} := H.equivFin.trans
    { toFun := fun i => ⟨⟨i, i.2.trans_le hn⟩, i.2⟩
      invFun := fun q => ⟨q.1, q.2⟩
      left_inv := fun _ => rfl
      right_inv := fun _ => rfl }
  let π : Perm (Fin n) := e.extendSubtype
  have hπ : ∀ p ∈ H, (π p : ℕ) < H.card := fun p hp => e.extendSubtype_mem p hp
  refine ⟨π, ?_⟩
  have : H.image (fun p => (π p : ℕ) / b) ⊆ Finset.range ((H.card + b - 1) / b) := by
    intro j hj
    obtain ⟨p, hp, rfl⟩ := Finset.mem_image.mp hj
    rw [Finset.mem_range, Nat.div_lt_iff_lt_mul hb]
    have h1 := hπ p hp
    have h2 : H.card ≤ (H.card + b - 1) / b * b := by
      have h3 := Nat.div_add_mod (H.card + b - 1) b
      have h4 := Nat.mod_lt (H.card + b - 1) hb
      rw [Nat.mul_comm ((H.card + b - 1) / b) b]
      omega
    omega
  simpa using Finset.card_le_card this

end Uia
