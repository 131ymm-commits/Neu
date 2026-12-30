/-!
# Стол и главы: когда упаковку не приходится распаковывать дважды

Поднятые упаковки лежат на столе, пока хватает места; первой уходит самая давняя. Если соседей по чтению разложить по многим
большим упаковкам, стол их не удержит, и одна страница может стоить целой упаковки. Глава — кусок чтения, чьи упаковки все
вместе помещаются на стол. Здесь доказано: внутри главы упаковка поднимается не больше раза, в каком порядке её ни читай, —
значит, внутри главы страницы можно раскладывать как угодно, хоть по похожести. А если у глав нет общих упаковок и стол сначала
пуст, меньше не распакует никакое правило уборки, даже знающее всё наперёд.

Модель проще кода: читает один поток. Образцы код просит сам, пока распаковывает похожую на них упаковку. Это такие же просьбы, а
порядок просьб в теореме любой, — лишь бы глава помещалась на стол вместе с образцами.
-/
namespace Uia.Desk
variable {P : Type} [DecidableEq P]

/-- Сколько занимают упаковки вместе. -/
def heft (size : P → Nat) (packs : List P) : Nat := (packs.map size).sum

/-- Что остаётся в этом месте: сколько влезет, начиная с самой свежей. -/
def keep (size : P → Nat) : Nat → List P → List P
  | _, [] => []
  | room, p :: rest => if size p ≤ room then p :: keep size (room - size p) rest else []

/-- Правило среды. Упаковка, о которой просят, становится самой свежей и остаётся на столе, прочие — пока влезают. Того, что
попросят дальше, правило не знает. -/
def ask (size : P → Nat) (room : Nat) (desk : List P) (p : P) (_later : List P) : List P :=
  p :: keep size (room - size p) (desk.erase p)

/-- Сколько распаковывает чтение, если стол убирают по правилу `next`: упаковку, которой на столе нет, — целиком. Правилу
дозволено знать всё, что ещё попросят. -/
def work (size : P → Nat) (next : List P → P → List P → List P) : List P → List P → Nat
  | _, [] => 0
  | desk, p :: later => (if p ∈ desk then 0 else size p) + work size next (next desk p later) later

omit [DecidableEq P] in
@[simp] theorem heft_cons (size : P → Nat) (p : P) (packs : List P) : heft size (p :: packs) = size p + heft size packs := by simp [heft]

theorem heft_erase (size : P → Nat) {p : P} {packs : List P} (h : p ∈ packs) : heft size packs = size p + heft size (packs.erase p) := by
  induction packs with
  | nil => simp at h
  | cons q rest ih =>
      by_cases e : q = p
      · subst e; simp
      · have := ih (by simpa [Ne.symm e] using h)
        rw [List.erase_cons_tail (by simpa using e)]
        simp only [heft_cons]; omega

/-- Разные упаковки из набора весят не больше всего набора. -/
theorem heft_le (size : P → Nat) : ∀ {some packs : List P}, some.Nodup → some ⊆ packs → heft size some ≤ heft size packs
  | [], _, _, _ => by simp [heft]
  | p :: rest, packs, once, inside => by
      have hp : p ∈ packs := inside (by simp)
      have ⟨new, once⟩ := List.nodup_cons.mp once
      rw [heft_erase size hp, heft_cons]
      refine Nat.add_le_add_left (heft_le size once fun q hq => ?_) _
      have ne : q ≠ p := fun e => new (e ▸ hq)
      exact (List.mem_erase_of_ne ne).mpr (inside (List.mem_cons_of_mem _ hq))

omit [DecidableEq P] in
/-- Что влезает целиком, остаётся целиком. -/
theorem keep_append (size : P → Nat) : ∀ (room : Nat) (fits rest : List P), heft size fits ≤ room →
    ∃ left, keep size room (fits ++ rest) = fits ++ left
  | room, [], rest, _ => ⟨keep size room rest, rfl⟩
  | room, p :: fits, rest, h => by
      simp only [heft_cons] at h
      obtain ⟨left, e⟩ := keep_append size (room - size p) fits rest (by omega)
      exact ⟨left, by simp [keep, show size p ≤ room by omega, e]⟩

/-- Уже поднятое в этой главе лежит на столе первым; всё, что глава распакует ещё, вместе с ним стоит не больше главы. Место на
столе упаковка занимает по своему весу `size`, а цена `cost` может быть любой. -/
theorem chapter_rest (size cost : P → Nat) (room : Nat) (packs : List P) (fits : heft size packs ≤ room) :
    ∀ (reading done rest : List P), done.Nodup → done ⊆ packs → reading ⊆ packs →
      work cost (ask size room) (done ++ rest) reading + heft cost done ≤ heft cost packs
  | [], done, rest, once, inside, _ => by simpa [work] using heft_le cost once inside
  | p :: reading, done, rest, once, inside, within => by
      have hp : p ∈ packs := within (by simp)
      have more : reading ⊆ packs := fun q hq => within (List.mem_cons_of_mem _ hq)
      by_cases h : p ∈ done
      · have weigh := heft_erase size h
        have price := heft_erase cost h
        have light := heft_le size once inside
        obtain ⟨left, e⟩ := keep_append size (room - size p) (done.erase p) rest (by omega)
        have once' : (p :: done.erase p).Nodup := List.nodup_cons.mpr ⟨fun hq => (once.mem_erase_iff.mp hq).1 rfl, once.erase p⟩
        have inside' : p :: done.erase p ⊆ packs := List.cons_subset.mpr ⟨hp, fun q hq => inside (List.mem_of_mem_erase hq)⟩
        have := chapter_rest size cost room packs fits reading (p :: done.erase p) left once' inside' more
        simp only [work, ask, List.mem_append, h, true_or, ite_true, List.erase_append_left _ h, e]
        simp only [heft_cons, List.cons_append] at this
        omega
      · have once' : (p :: done).Nodup := List.nodup_cons.mpr ⟨h, once⟩
        have inside' : p :: done ⊆ packs := List.cons_subset.mpr ⟨hp, inside⟩
        have light := heft_le size once' inside'
        simp only [heft_cons] at light
        obtain ⟨left, e⟩ := keep_append size (room - size p) done (rest.erase p) (by omega)
        have := chapter_rest size cost room packs fits reading (p :: done) left once' inside' more
        simp only [work, ask, List.erase_append_right _ h, e]
        simp only [heft_cons, List.cons_append] at this
        split <;> omega

/-- **Глава распаковывает не больше, чем весит,** — с любого стола и в любом порядке чтения, какую цену упаковкам ни назначь. -/
theorem chapter_cost (size cost : P → Nat) (room : Nat) (packs desk reading : List P) (fits : heft size packs ≤ room)
    (within : reading ⊆ packs) : work cost (ask size room) desk reading ≤ heft cost packs := by
  simpa [heft] using chapter_rest size cost room packs fits reading [] desk List.nodup_nil (List.nil_subset _) within

/-- Цена, по которой видно, сколько раз подняли одну упаковку: она стоит единицу, прочие — ничего. -/
def only (p : P) : P → Nat := fun q => if q = p then 1 else 0

theorem heft_only (p : P) : ∀ {packs : List P}, packs.Nodup → heft (only p) packs ≤ 1
  | [], _ => by simp [heft]
  | q :: rest, once => by
      have ⟨new, once⟩ := List.nodup_cons.mp once
      have more := heft_only p once
      by_cases e : q = p
      · have none : ∀ l : List P, p ∉ l → heft (only p) l = 0 := by
          intro l
          induction l with
          | nil => simp [heft]
          | cons r l ih =>
              intro h
              have ⟨a, b⟩ := List.ne_and_not_mem_of_not_mem_cons h
              simp [only, Ne.symm a, ih b]
        simp [only, e, none rest (e ▸ new)]
      · simpa [only, e] using more

/-- **Глава поднимает каждую упаковку не больше раза** — с любого стола и в любом порядке чтения. -/
theorem chapter_once (size : P → Nat) (room : Nat) (packs desk reading : List P) (fits : heft size packs ≤ room) (apart : packs.Nodup)
    (within : reading ⊆ packs) (p : P) : work (only p) (ask size room) desk reading ≤ 1 :=
  Nat.le_trans (chapter_cost size (only p) room packs desk reading fits within) (heft_only p apart)

/-- Прочитать одно за другим — заплатить за первое, а потом за второе, с того стола, какой остался. -/
theorem work_append (size : P → Nat) (room : Nat) : ∀ (desk first second : List P), ∃ left,
    work size (ask size room) desk (first ++ second) = work size (ask size room) desk first + work size (ask size room) left second
  | desk, [], _ => ⟨desk, by simp [work]⟩
  | desk, p :: first, second => by
      obtain ⟨left, e⟩ := work_append size room (ask size room desk p first) first second
      exact ⟨left, by simp only [List.cons_append, work, Nat.add_assoc, ← e]; rfl⟩

/-- **Чтение главами** распаковывает не больше, чем весят главы: каждая упаковка — столько раз, сколько глав она задевает. -/
theorem chapters_sum (size : P → Nat) (room : Nat) : ∀ (book : List (List P × List P)) (desk : List P),
    (∀ c ∈ book, heft size c.2 ≤ room ∧ c.1 ⊆ c.2) →
      work size (ask size room) desk (book.map Prod.fst).flatten ≤ (book.map fun c => heft size c.2).sum
  | [], _, _ => by simp [work]
  | c :: book, desk, h => by
      have ⟨fits, within⟩ := h c (by simp)
      have here := chapter_cost size size room c.2 desk c.1 fits within
      simp only [List.map_cons, List.flatten_cons, List.sum_cons]
      obtain ⟨left, e⟩ := work_append size room desk c.1 (book.map Prod.fst).flatten
      have rest := chapters_sum size room book left fun d hd => h d (List.mem_cons_of_mem _ hd)
      omega

/-- **Меньше не выйдет ни у кого.** Правило уборки любое, хоть знающее всё наперёд, лишь бы упаковки не появлялись на столе
сами. -/
theorem nobody_less (size : P → Nat) (next : List P → P → List P → List P) (honest : ∀ desk p later, next desk p later ⊆ p :: desk) :
    ∀ (reading desk needed : List P), needed.Nodup → needed ⊆ reading → (∀ p ∈ needed, p ∉ desk) →
      heft size needed ≤ work size next desk reading
  | [], _, needed, _, inside, _ => by simp [List.subset_nil.mp inside, heft]
  | p :: reading, desk, needed, once, inside, absent => by
      have later : ∀ q ∈ needed, q ≠ p → q ∈ reading ∧ q ∉ next desk p reading := fun q hq ne =>
        ⟨(List.mem_cons.mp (inside hq)).resolve_left ne, fun h => (List.mem_cons.mp (honest _ _ _ h)).elim ne (absent q hq)⟩
      by_cases h : p ∈ needed
      · have rest := nobody_less size next honest reading (next desk p reading) (needed.erase p) (once.erase p)
          (fun q hq => (later q (List.mem_of_mem_erase hq) (once.mem_erase_iff.mp hq).1).1)
          (fun q hq => (later q (List.mem_of_mem_erase hq) (once.mem_erase_iff.mp hq).1).2)
        rw [heft_erase size h]
        simp only [work, absent p h, ite_false]
        omega
      · have rest := nobody_less size next honest reading (next desk p reading) needed once
          (fun q hq => (later q hq fun e => h (e ▸ hq)).1) (fun q hq => (later q hq fun e => h (e ▸ hq)).2)
        simp only [work]
        omega

/-- Правило среды честное: само на столе ничего не появляется. -/
theorem ask_honest (size : P → Nat) (room : Nat) (desk : List P) (p : P) (later : List P) : ask size room desk p later ⊆ p :: desk := by
  have inside : ∀ (room : Nat) (l : List P), keep size room l ⊆ l := by
    intro room l
    induction l generalizing room with
    | nil => simp [keep]
    | cons q rest ih =>
        simp only [keep]
        split
        · exact List.cons_subset_cons _ (ih _)
        · exact List.nil_subset _
  exact List.cons_subset_cons _ (List.Subset.trans (inside _ _) (List.erase_subset))

/-- **Главами — лучше всех.** Если у глав нет общих упаковок, а стол сначала пуст, никакое правило уборки, даже знающее всё
наперёд, не распакует меньше, чем среда. -/
theorem chapters_best (size : P → Nat) (room : Nat) (book : List (List P × List P)) (next : List P → P → List P → List P)
    (honest : ∀ desk p later, next desk p later ⊆ p :: desk) (fits : ∀ c ∈ book, heft size c.2 ≤ room ∧ c.1 ⊆ c.2)
    (all : ∀ c ∈ book, c.2 ⊆ c.1) (apart : (book.map Prod.snd).flatten.Nodup) :
    work size (ask size room) [] (book.map Prod.fst).flatten ≤ work size next [] (book.map Prod.fst).flatten := by
  have most := chapters_sum size room book [] fits
  have least := nobody_less size next honest (book.map Prod.fst).flatten [] (book.map Prod.snd).flatten apart
    (fun p hp => by
      simp only [List.mem_flatten, List.mem_map] at hp ⊢
      obtain ⟨_, ⟨c, hc, rfl⟩, h⟩ := hp
      exact ⟨c.1, ⟨c, hc, rfl⟩, all c hc h⟩) (by simp)
  have same : heft size (book.map Prod.snd).flatten = (book.map fun c => heft size c.2).sum := by
    clear most least fits all apart
    induction book with
    | nil => simp [heft]
    | cons c book ih => simp only [heft, List.map_cons, List.flatten_cons, List.map_append, List.sum_append, List.sum_cons] at ih ⊢; omega
  omega

/-- Вразброс — хуже: на столе две упаковки по 16, просят по очереди четыре, и каждая просьба стоит целой упаковки.
Те же восемь просьб главами по две упаковки — вдвое дешевле, а чем больше страниц в упаковке, тем разрыв больше. -/
theorem scattered : work (fun _ : Nat => 16) (ask (fun _ => 16) 32) [] [0, 1, 2, 3, 0, 1, 2, 3] = 128 ∧
    work (fun _ : Nat => 16) (ask (fun _ => 16) 32) [] [0, 1, 0, 1, 2, 3, 2, 3] = 64 := by decide

end Uia.Desk
