/-!
# Кошелёк: когда переезд платный в обе стороны

`Rule.lean` считает, что опустить кусок ничего не стоит. У среды это не так: и в быстрый дом, и обратно нужное
переезжает ночной работой. Домов здесь два. Быстрый берёт плату за каждые сутки (`rent`), плотный — за каждый запуск
(`wait`); переезд стоит `up` в быстрый и `down` в плотный.

Правило: каждый запуск кладёт в кошелёк цену ожидания, каждые сутки забирают из него плату за место, а вмещает он ровно
один переезд туда и обратно. Опустел — живи в плотном доме, наполнился — в быстром, иначе оставайся, где живёшь. Доказано:
* `wallet_three` — правило платит не больше чем втрое против того, кто знает будущее, с добавкой от того, что сутки и
  запуски не дробятся, и одним переездом сверх того;
* `three_is_best` — лучше втрое не обещает никакое правило, которое не знает будущего и не бросает монету;
* `wallet_is_rule` — кошелёк — как раз такое правило;
* `earned` — кого запускают слишком редко, тот в быстрый дом не попадёт.
В самой среде этого правила нет: она живёт по `Rule.lean`.
-/
-- случаи разбираются одним списком: в каждом лишнее своё
set_option linter.unusedSimpArgs false
namespace Uia

/-- Что случилось: прошли сутки или программу запустили. -/
inductive Event where
  | day
  | launch

/-- Цены: сутки в быстром доме, запуск из плотного, переезд в быстрый и переезд в плотный. -/
structure Price where
  rent : Nat
  wait : Nat
  up : Nat
  down : Nat

namespace Price
variable (p : Price)

/-- Переезд туда и обратно: столько вмещает кошелёк. -/
def trip : Nat := p.up + p.down

/-- Во что событие обойдётся тому, кто живёт в быстром доме (`true`) или в плотном (`false`). -/
def pay : Event → Bool → Nat
  | .day, true => p.rent
  | .launch, false => p.wait
  | _, _ => 0

/-- Цена переезда. -/
def move : Bool → Bool → Nat
  | false, true => p.up
  | true, false => p.down
  | _, _ => 0

/-- Кошелёк после события: запуск кладёт в него цену ожидания, сутки снимают плату за место. -/
def purse (y : Nat) : Event → Nat
  | .day => y - p.rent
  | .launch => min (y + p.wait) p.trip

/-- Где жить: пуст — в плотном доме, полон — в быстром, иначе там же, где жил. -/
def home (h : Bool) (y : Nat) : Bool := if y = 0 then false else if y = p.trip then true else h

/-- Полная цена правила: дом `h`, в кошельке `y`. -/
def wallet (h : Bool) (y : Nat) : List Event → Nat
  | [] => 0
  | e :: rest => p.pay e h + p.move h (p.home h (p.purse y e)) + wallet (p.home h (p.purse y e)) (p.purse y e) rest

/-- Полная цена всезнающего: перед каждым событием он выбирает дом сам. -/
def path (k : Bool) : List (Event × Bool) → Nat
  | [] => 0
  | (e, k') :: rest => p.move k k' + p.pay e k' + path k' rest

/-- Запас правила, умноженный на `2 * trip`. -/
def store (h : Bool) (y : Nat) : Int :=
  let c : Int := p.trip; let m : Int := c + p.rent + p.wait
  if h then 2 * c * (p.down + p.rent) - m * y else m * y

/-- Запас всезнающего. -/
def edge (k : Bool) (y : Nat) : Int :=
  let c : Int := p.trip; let m : Int := c + p.rent + p.wait
  if k then (2 * c + m) * (y - p.up) else (2 * c + m) * (p.up - y)

/-- Переезд всезнающего. -/
theorem edge_move (k k' : Bool) (y : Nat) (hy : y ≤ p.trip) :
    p.edge k y - p.edge k' y ≤ 2 * (3 * p.trip + p.rent + p.wait) * p.move k k' := by
  have hc : p.trip = p.up + p.down := rfl
  generalize hM : (3 * p.trip + p.rent + p.wait : Int) = M
  have hM0 : 0 ≤ M := by omega
  have hm : (2 * (p.trip : Int) + (p.trip + p.rent + p.wait)) = M := by omega
  cases k <;> cases k' <;> simp only [edge, move, hm] <;> simp
  · have := Int.mul_le_mul_of_nonneg_left (show ((p.up : Int) - y) - (y - p.up) ≤ 2 * p.up by omega) hM0
    grind
  · have := Int.mul_le_mul_of_nonneg_left (show ((y : Int) - p.up) - (p.up - y) ≤ 2 * p.down by omega) hM0
    grind

/-- Сутки. -/
theorem step_day (h k : Bool) (y : Nat) (hc : 0 < p.trip) (hy : y ≤ p.trip) :
    2 * p.trip * (p.pay .day h + p.move h (p.home h (p.purse y .day)) : Nat) + p.store (p.home h (p.purse y .day)) (p.purse y .day) - p.edge k (p.purse y .day)
      ≤ p.store h y - p.edge k y + 2 * (3 * p.trip + p.rent + p.wait) * p.pay .day k := by
  have hc' : (p.trip : Int) = p.up + p.down := by simp [trip]
  have hc0 : (0 : Int) ≤ p.trip := by omega
  have hm0 : (0 : Int) ≤ (p.trip + p.rent + p.wait) := by omega
  simp only [purse]
  rcases Nat.lt_or_ge p.rent y with g | g
  · -- кошелёк не опустел
    obtain ⟨z, rfl⟩ : ∃ z, y = p.rent + z := ⟨y - p.rent, by omega⟩
    have hz : p.rent + z - p.rent = z := by omega
    have hz0 : z ≠ 0 := by omega
    have k1 := Int.mul_nonneg hc0 (show (0 : Int) ≤ p.rent by omega)
    have k2 := Int.mul_nonneg hm0 (show (0 : Int) ≤ p.rent by omega)
    have k3 := Int.mul_nonneg hc0 (show (0 : Int) ≤ p.wait by omega)
    have k4 : (p.trip : Int) * p.trip = p.trip * p.up + p.trip * p.down := by rw [← Int.mul_add, ← hc']
    by_cases e : z = p.trip
    · have : p.rent = 0 := by omega
      cases h <;> cases k <;> simp only [hz, home, hz0, e, store, edge, pay, move, ite_true, ite_false] <;> simp [this] <;> grind
    · cases h <;> cases k <;> simp only [hz, home, hz0, e, store, edge, pay, move, ite_true, ite_false] <;> simp <;> grind
  · -- опустел: переезд в плотный дом
    have hz : y - p.rent = 0 := by omega
    have k1 := Int.mul_nonneg hc0 (show (0 : Int) ≤ p.rent - y by omega)
    have k2 := Int.mul_nonneg hm0 (show (0 : Int) ≤ p.rent - y by omega)
    have k3 := Int.mul_nonneg hc0 (show (0 : Int) ≤ y by omega)
    have k4 := Int.mul_nonneg hm0 (show (0 : Int) ≤ y by omega)
    cases h <;> cases k <;> simp only [hz, home, store, edge, pay, move, ite_true] <;> simp <;> grind

/-- Запуск. -/
theorem step_launch (h k : Bool) (y : Nat) (hc : 0 < p.trip) (hy : y ≤ p.trip) :
    2 * p.trip * (p.pay .launch h + p.move h (p.home h (p.purse y .launch)) : Nat) + p.store (p.home h (p.purse y .launch)) (p.purse y .launch) - p.edge k (p.purse y .launch)
      ≤ p.store h y - p.edge k y + 2 * (3 * p.trip + p.rent + p.wait) * p.pay .launch k := by
  have hc' : (p.trip : Int) = p.up + p.down := by simp [trip]
  have hc0 : (0 : Int) ≤ p.trip := by omega
  have hm0 : (0 : Int) ≤ (p.trip + p.rent + p.wait) := by omega
  have k4 : (p.trip : Int) * p.trip = p.trip * p.up + p.trip * p.down := by rw [← Int.mul_add, ← hc']
  simp only [purse]
  rcases Nat.lt_or_ge (y + p.wait) p.trip with g | g
  · -- кошелёк не полон
    have hz : min (y + p.wait) p.trip = y + p.wait := Nat.min_eq_left (by omega)
    have hz1 : y + p.wait ≠ p.trip := by omega
    have k1 := Int.mul_nonneg hc0 (show (0 : Int) ≤ p.rent by omega)
    have k2 := Int.mul_nonneg hm0 (show (0 : Int) ≤ p.wait by omega)
    have k3 := Int.mul_nonneg hc0 (show (0 : Int) ≤ p.wait by omega)
    by_cases e : y + p.wait = 0
    · have e1 : p.wait = 0 := by omega
      have e2 : y = 0 := by omega
      subst e2
      cases h <;> cases k <;> simp only [hz, home, e, store, edge, pay, move, ite_true, ite_false] <;> simp [e1] <;> grind
    · cases h <;> cases k <;> simp only [hz, home, hz1, e, store, edge, pay, move, ite_true, ite_false] <;> simp <;> grind
  · -- полон: переезд в быстрый дом
    have hz : min (y + p.wait) p.trip = p.trip := Nat.min_eq_right g
    have hz0 : p.trip ≠ 0 := by omega
    have k1 := Int.mul_nonneg hc0 (show (0 : Int) ≤ p.trip - y by omega)
    have k2 := Int.mul_nonneg hm0 (show (0 : Int) ≤ p.trip - y by omega)
    have k3 := Int.mul_nonneg hc0 (show (0 : Int) ≤ p.wait - (p.trip - y) by omega)
    have k5 := Int.mul_nonneg hm0 (show (0 : Int) ≤ p.wait - (p.trip - y) by omega)
    cases h <;> cases k <;> simp only [hz, home, hz0, store, edge, pay, move, ite_true, ite_false] <;> simp <;> grind

theorem purse_le (y : Nat) (e : Event) (hy : y ≤ p.trip) : p.purse y e ≤ p.trip := by
  cases e <;> simp only [purse] <;> omega

/-- Вся жизнь: что заплатило правило, покрыто ценой всезнающего и запасами на концах. -/
theorem wallet_ledger (hc : 0 < p.trip) (life : List (Event × Bool)) : ∀ (h k : Bool) (y : Nat), y ≤ p.trip →
    ∃ (h' k' : Bool) (y' : Nat), y' ≤ p.trip ∧
      2 * p.trip * p.wallet h y (life.map Prod.fst) + p.store h' y' - p.edge k' y'
        ≤ p.store h y - p.edge k y + 2 * (3 * p.trip + p.rent + p.wait) * p.path k life := by
  induction life with
  | nil => intro h k y hy; exact ⟨h, k, y, hy, by simp [wallet, path]⟩
  | cons x rest ih =>
      intro h k y hy
      obtain ⟨e, k'⟩ := x
      obtain ⟨h2, k2, y2, hy2, H⟩ := ih (p.home h (p.purse y e)) k' (p.purse y e) (p.purse_le y e hy)
      refine ⟨h2, k2, y2, hy2, ?_⟩
      have M := p.edge_move k k' y hy
      have T : 2 * p.trip * (p.pay e h + p.move h (p.home h (p.purse y e)) : Nat) + p.store (p.home h (p.purse y e)) (p.purse y e) - p.edge k' (p.purse y e)
          ≤ p.store h y - p.edge k' y + 2 * (3 * p.trip + p.rent + p.wait) * p.pay e k' := by
        cases e with
        | day => exact p.step_day h k' y hc hy
        | launch => exact p.step_launch h k' y hc hy
      simp only [List.map_cons, wallet, path]
      generalize p.wallet (p.home h (p.purse y e)) (p.purse y e) (rest.map Prod.fst) = W at *
      generalize p.path k' rest = P at *
      generalize p.home h (p.purse y e) = z at *
      generalize p.pay e h = a at *
      generalize p.pay e k' = b at *
      generalize p.move h z = c at *
      generalize p.move k k' = d at *
      push_cast at *
      simp only [Int.mul_add] at *
      omega

/-- **Кошелёк платит не больше чем втрое**, с добавкой от того, что сутки и запуски не дробятся: против любого,
кто знает будущее, если тому подарить один переезд туда и обратно. Начинают оба в плотном доме. -/
theorem wallet_three (hc : 0 < p.trip) (life : List (Event × Bool)) :
    p.trip * p.wallet false 0 (life.map Prod.fst) ≤ (3 * p.trip + p.rent + p.wait) * (p.path false life + p.trip) := by
  obtain ⟨h, k, y, hy, H⟩ := p.wallet_ledger hc life false false 0 (Nat.zero_le _)
  have hc' : (p.trip : Int) = p.up + p.down := by simp [trip]
  have hc0 : (0 : Int) ≤ p.trip := by omega
  have hm0 : (0 : Int) ≤ (p.trip + p.rent + p.wait) := by omega
  have hM0 : (0 : Int) ≤ (3 * p.trip + p.rent + p.wait) := by omega
  -- запас правила в конце не меньше, чем минус `m * trip`; запас всезнающего не больше `M * trip`
  have k1 := Int.mul_nonneg hm0 (show (0 : Int) ≤ p.trip - y by omega)
  have k2 := Int.mul_nonneg hm0 (show (0 : Int) ≤ y by omega)
  have k3 := Int.mul_nonneg hc0 (show (0 : Int) ≤ p.down + p.rent by omega)
  have k4 := Int.mul_nonneg hM0 (show (0 : Int) ≤ p.trip - y by omega)
  have k5 := Int.mul_nonneg hM0 (show (0 : Int) ≤ y by omega)
  have k6 := Int.mul_nonneg hM0 (show (0 : Int) ≤ p.up by omega)
  have k7 := Int.mul_nonneg hM0 (show (0 : Int) ≤ p.down by omega)
  have k8 := Int.mul_nonneg hc0 hc0
  have k9 : (3 * p.trip + p.rent + p.wait : Int) * p.trip = (3 * p.trip + p.rent + p.wait) * p.up + (3 * p.trip + p.rent + p.wait) * p.down := by
    rw [← Int.mul_add, ← hc']
  have G : (p.trip : Int) * p.wallet false 0 (life.map Prod.fst) ≤ (3 * p.trip + p.rent + p.wait) * (p.path false life + p.trip) := by
    generalize p.wallet false 0 (life.map Prod.fst) = W at *
    generalize p.path false life = P at *
    cases h <;> cases k <;> simp only [store, edge, ite_true] at H <;> simp at H <;> grind
  exact_mod_cast G

/-! ## Лучше втрое нельзя

Правило без монеты и без знания будущего — это функция: по тому, что уже было, она говорит, где жить. -/

/-- Полная цена любого такого правила; `past` — то, что уже было, последнее впереди. -/
def online (f : List Event → Bool) (past : List Event) : List Event → Nat
  | [] => 0
  | e :: rest => p.pay e (f past) + p.move (f past) (f (e :: past)) + online f (e :: past) rest

/-- Худшее, что может случиться с живущим в этом доме: платит всегда он, а живущий в другом не платит. -/
def against (h : Bool) : Event := if h then .day else .launch

/-- Жизнь назло правилу `f`. -/
def cruel (f : List Event → Bool) (past : List Event) : Nat → List Event
  | 0 => []
  | n + 1 => against (f past) :: cruel f (against (f past) :: past) n

/-- Трое соперников: один живёт там же, где правило, двое — в другом доме. Правило переезжает — один из двоих
переезжает ему навстречу, и всё снова так же. `j` — кто сейчас живёт вместе с правилом. -/
def rival (f : List Event → Bool) (i : Fin 3) (past : List Event) (j : Fin 3) : Nat → List (Event × Bool)
  | 0 => []
  | n + 1 => (against (f past), if i = j then f past else !f past) ::
      rival f i (against (f past) :: past) (if f (against (f past) :: past) = f past then j else j + 1) n

theorem rival_life (f : List Event → Bool) (i : Fin 3) : ∀ n past j, (rival f i past j n).map Prod.fst = cruel f past n := by
  intro n
  induction n with
  | zero => intros; rfl
  | succ n ih => intro past j; simp [rival, cruel, ih]

/-- Переехать заранее не дешевле, чем переехать, когда надо. -/
theorem path_split (k k' : Bool) (l : List (Event × Bool)) : p.path k l ≤ p.move k k' + p.path k' l := by
  cases l with
  | nil => simp [path]
  | cons x r => obtain ⟨e, z⟩ := x; simp only [path]; cases k <;> cases k' <;> cases z <;> simp [move] <;> omega

/-- Втроём соперники платят столько же, сколько одно правило, с точностью до одного переезда. -/
theorem three_rivals (f : List Event → Bool) : ∀ n past (j : Fin 3),
    p.path (if 0 = j then f past else !f past) (rival f 0 past j n) + p.path (if 1 = j then f past else !f past) (rival f 1 past j n)
      + p.path (if 2 = j then f past else !f past) (rival f 2 past j n)
      ≤ p.online f past (cruel f past n) + (if f past then p.up else p.down) := by
  intro n
  induction n with
  | zero => intros; simp [rival, path, cruel, online]
  | succ n ih =>
      intro past j
      simp only [rival, cruel, online, path]
      generalize hq : against (f past) :: past = past' at *
      have H := ih past' (if f past' = f past then j else j + 1)
      generalize hj : (if f past' = f past then j else j + 1) = j' at *
      have s0 := p.path_split (if 0 = j then f past else !f past) (if 0 = j' then f past' else !f past') (rival f 0 past' j' n)
      have s1 := p.path_split (if 1 = j then f past else !f past) (if 1 = j' then f past' else !f past') (rival f 1 past' j' n)
      have s2 := p.path_split (if 2 = j then f past else !f past) (if 2 = j' then f past' else !f past') (rival f 2 past' j' n)
      generalize rival f 0 past' j' n = r0 at *
      generalize rival f 1 past' j' n = r1 at *
      generalize rival f 2 past' j' n = r2 at *
      generalize p.online f past' (cruel f past' n) = w at *
      generalize f past = h at *
      generalize f past' = h' at *
      have hj3 : j = 0 ∨ j = 1 ∨ j = 2 := by omega
      rcases hj3 with rfl | rfl | rfl <;> cases h <;> cases h' <;> simp at hj <;> subst hj <;> simp [against, pay, move] at * <;> omega

/-- Назло живущий платит каждый раз. -/
theorem cruel_pays (f : List Event → Bool) : ∀ n past, n * min p.rent p.wait ≤ p.online f past (cruel f past n) := by
  intro n
  induction n with
  | zero => intros; simp
  | succ n ih =>
      intro past
      have H := ih (against (f past) :: past)
      simp only [cruel, online, Nat.succ_mul]
      generalize p.online f _ _ = w at *
      generalize p.move _ _ = m
      cases f past <;> simp [against, pay] at * <;> omega

/-- **Лучше втрое нельзя.** Для любого правила, которое не знает будущего и не бросает монету, найдётся сколь угодно
длинная жизнь, за которую всезнающий заплатил бы втрое меньше, — с точностью до трёх переездов туда и обратно. -/
theorem three_is_best (f : List Event → Bool) (n : Nat) : ∃ life : List (Event × Bool), life.length = n ∧
    3 * p.path (f []) life ≤ p.online f [] (life.map Prod.fst) + 3 * p.trip ∧
    n * min p.rent p.wait ≤ p.online f [] (life.map Prod.fst) := by
  have H := p.three_rivals f n [] 0
  have s1 := p.path_split (f []) (!f []) (rival f 1 [] 0 n)
  have s2 := p.path_split (f []) (!f []) (rival f 2 [] 0 n)
  have long : ∀ n past, (cruel f past n).length = n := by
    intro n; induction n with
    | zero => intros; rfl
    | succ n ih => intro past; simp [cruel, ih]
  have len : ∀ i, (rival f i [] 0 n).length = n := by
    intro i; have := congrArg List.length (rival_life f i n [] 0); rwa [List.length_map, long] at this
  have grow := p.cruel_pays f n []
  have h0 := rival_life f 0 n [] 0
  have h1 := rival_life f 1 n [] 0
  have h2 := rival_life f 2 n [] 0
  have bound : p.path (f []) (rival f 0 [] 0 n) + p.path (f []) (rival f 1 [] 0 n) + p.path (f []) (rival f 2 [] 0 n)
      ≤ p.online f [] (cruel f [] n) + 3 * p.trip := by
    simp at H
    generalize p.online f [] (cruel f [] n) = w at *
    generalize f [] = h at *
    cases h <;> simp [move, trip] at * <;> omega
  by_cases a : p.path (f []) (rival f 0 [] 0 n) ≤ p.path (f []) (rival f 1 [] 0 n) ∧ p.path (f []) (rival f 0 [] 0 n) ≤ p.path (f []) (rival f 2 [] 0 n)
  · exact ⟨_, len 0, by rw [h0]; omega, by rw [h0]; exact grow⟩
  · by_cases b : p.path (f []) (rival f 1 [] 0 n) ≤ p.path (f []) (rival f 2 [] 0 n)
    · exact ⟨_, len 1, by rw [h1]; omega, by rw [h1]; exact grow⟩
    · exact ⟨_, len 2, by rw [h2]; omega, by rw [h2]; exact grow⟩

/-- Дом и кошелёк после всего, что было. -/
def after (past : List Event) : Bool × Nat := past.foldr (fun e s => (p.home s.1 (p.purse s.2 e), p.purse s.2 e)) (false, 0)

/-- Кошелёк — тоже правило без знания будущего: теорема выше сказана и о нём. -/
theorem wallet_is_rule (events : List Event) : p.wallet false 0 events = p.online (fun past => (p.after past).1) [] events := by
  have : ∀ (events past : List Event), p.wallet (p.after past).1 (p.after past).2 events = p.online (fun past => (p.after past).1) past events := by
    intro events
    induction events with
    | nil => intros; rfl
    | cons e rest ih => intro past; have := ih (e :: past); simp only [after, List.foldr_cons] at this; simp [wallet, online, after, this]
  exact this events []

/-- Сколько раз запускали. -/
def launches : List Event → Nat
  | [] => 0
  | .launch :: rest => launches rest + 1
  | .day :: rest => launches rest

/-- **Быстрый дом надо заслужить.** Кого запускали так редко, что ожидание вместе не набрало цены переезда туда и
обратно, тот в быстрый дом не попадёт. -/
theorem earned (past : List Event) (h : (p.after past).1 = true) : p.trip ≤ launches past * p.wait := by
  have : ∀ past, (p.after past).2 ≤ launches past * p.wait ∧ ((p.after past).1 = true → p.trip ≤ launches past * p.wait) := by
    intro past
    induction past with
    | nil => simp [after, launches]
    | cons e rest ih =>
        obtain ⟨a, b⟩ := ih
        have e1 : p.after (e :: rest) = (p.home (p.after rest).1 (p.purse (p.after rest).2 e), p.purse (p.after rest).2 e) := rfl
        rw [e1]
        generalize (p.after rest).1 = x at *
        generalize (p.after rest).2 = y at *
        cases e <;> simp only [launches, purse, home, Nat.succ_mul] <;> generalize launches rest * p.wait = q at * <;>
          refine ⟨by omega, fun full => ?_⟩
        · by_cases u : y - p.rent = 0
          · simp [u] at full
          · by_cases v : y - p.rent = p.trip
            · omega
            · exact b (by simpa [u, v] using full)
        · by_cases v : min (y + p.wait) p.trip = p.trip
          · omega
          · by_cases u : min (y + p.wait) p.trip = 0
            · simp [u] at full
            · have := b (by simpa [u, v] using full); omega
  exact (this past).2 h

end Price
end Uia
