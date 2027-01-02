"""SOCIAL-3 — вырастить мозг или добавить партнёра. Слова автора 15.12.2026: «Да, начинай опыт с партнёром»; вопрос — 14.12.2026:
«Тут важно угодать с переходом уровня. Когда выгоднее проводить индивидуальные азменения, а когда выходить на уровень социума. И опять же
какого социума? многоклеточности или роевому интеректу. Нужно пробовать смотреть.» — «Или  полноценному социуму». Разведка, не тест.
Устройство и ожидания — docs/2026-12-15_kid_partner.md; литература — docs/prior_art/2026-12-15_PARTNER.md.

Детство: малыш A (GRU, H_A = 64) видит только цифры a (от старшей) и код задачи; учит 8 задач про одно число a (OLD), STEPS1 шагов.
У всех и всегда после последней цифры — шаг «дослушать» (цифры нет), как у пары в kid/social.py.
Новые уроки: 8 задач, где нужны оба числа (NEW — те же, что NAMES в kid/social.py, и те же мерные наборы tests(12345)), STEPS2 шагов;
старые задачи на новых уроках не учатся (мера — что от них осталось у A).
Ветви (`ARMS`) — от одного и того же A: детство одно на сид, бит в бит одинаковое у всех ветвей (в json — отпечаток child_sha).
Добавленный бюджет параметров — как у ветви cells (новая клетка H_B = 64 и связь в A); рост и язык — наименьший размер, при котором
добавлено не меньше (`sizes`):
- grow<v> — вырастить: +n новых нейронов и вход b (11: цифра b или «не видно»); каждая цифра b видна с вероятностью v, маска — новая
  на каждый пример (grow100, grow95, grow90, grow75, grow50, grow0). Рост сохраняет функцию: вход b в старые нейроны — нули, выходы новых
  нейронов (к старым нейронам и в ответ) — нули; входы новых нейронов — случайные (как kid/dup.py, split="fresh").
- growr100 — рост со случайным стартом (random pad, Net2Net — по обзору литературы): все новые связи случайные, функция не сохраняется; v = 1.
- see100 — только вход b (нулевой старт), без новых нейронов: ёмкость без роста (по обзору литературы); v = 1.
- cells — добавить клетку: B видит b; A и B связаны сигналом из 10 чисел (tanh), градиент идёт через сигнал в партнёра,
  ответ организма — среднее логитов (как cellsd в kid/levels.py). Вход сигнала в A — нули при рождении связи.
- cellscut — cells с сигналом, замороженным в нуле (по обзору литературы; как cellscut в kid/levels.py): клетка без связи.
- talk — добавить собеседника: B видит b, язык из 10 символов (REINFORCE, как kid/social.py), каждый отвечает сам, мера — среднее двух.
- cut — talk с перерезанным каналом (партнёр без связи).
- scratch — свежий мозг размера выросшего, видит всё (v = 1), без детства (что даёт старый мозг).
- scratchcells — свежая пара клеток размеров ветви cells, без детства.
Оптимизатор A (Adam) на новых уроках у всех ветвей начинается заново (моменты и счётчик — нули).
По проверке кода до запуска (docs/2026-12-15_kid_partner.md, «Проверка кода»): маски видимости на проверке — свои на задачу × длину
и 16 повторов (eval_mask; прежде одна маска на форму набора); все ветви сида — в одном задании с одним детством (run_seed, ветвь "all");
у talk и cut — общий ответ пары (_joint); в json — сохранение функции при сборке (preserve), процессор, версия numpy, точность по длинам
(new_len) и у роста — на примерах, где видны все цифры b (new_len_full).
Потоки случайных чисел (одинаковы у всех ветвей одного сида): детство — данные [сид, 1], веса A [сид, 2]; новые уроки — данные [сид, 11],
B [сид, 3], свежий мозг (и клетка A у scratchcells) [сид, 4], речь [сид, 5], новые части A (рост, выход сигнала, речь) [сид, 6],
маска видимости [сид, 8]; на проверке маски — поток [7, задача, длина, повтор] (одни для всех точек кривой и сидов).
python3 kid/partner.py <ветвь|all> <сид0> <сид1> <out> [шагов детства] [шагов новых уроков]; LAB_PAR — сидов (у "all" — ветвей) параллельно,
SOC_EVERY — шагов между проверками, PART_REPS — масок на проверке."""
import copy, hashlib, json, os, sys, time
import numpy as np
os.environ.setdefault("KID_TASKS", "matmul"); os.environ.setdefault("KID_LEN", "7")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2
import social as so  # Kid (GRU), мерные наборы новых задач, константы речи
import levels as lv  # step_back, clip
from social import Kid, onehot

OLD = ["чётность a", "a mod 3", "сумма цифр a mod 10", "a mod 9", "a mod 4", "наибольшая цифра a", "сколько семёрок в a, до 9",
       "последняя ненулевая цифра a"]
NEW = list(so.NAMES)
FAMS = [[n for n, _ in kid2.FAM].index(x) for x in OLD + NEW]
D, C, K, M_SIG = 10, 10, 10, 10
NT = len(OLD) + len(NEW)            # код задачи — 16: старые 0..7, новые 8..15
H_A = int(os.environ.get("PART_H", 64)); H_B = H_A
IN_A = D + NT                        # вход A в детстве: своя цифра, код задачи
IN_SOLO = D + NT + D + 1             # вход выросшего (и свежего) мозга: цифра a, код задачи, цифра b или «не видно»
IN_CELL = D + NT + M_SIG + 1         # вход клетки: своя цифра, код задачи, сигнал партнёра, «кто я»
IN_TALK = D + NT + K + 1 + 1         # вход собеседника: своя цифра, код задачи, символ партнёра (K + «тишина»), «кто я»
GROW = {"grow100": (1., True, "zero"), "grow95": (.95, True, "zero"), "grow90": (.9, True, "zero"), "grow75": (.75, True, "zero"),
        "grow50": (.5, True, "zero"), "grow0": (0., True, "zero"),
        "growr100": (1., True, "rand"),   # (видимость b, новые нейроны, старт новых связей)
        "see100": (1., False, "zero")}
CELLS = ("cells", "cellscut", "scratchcells"); TALK = ("talk", "cut")
R_EVAL = int(os.environ.get("PART_REPS", 16))  # маски видимости на проверке при 0 < v < 1 (по проверке кода до запуска)
ARMS = list(GROW) + ["cells", "cellscut", "talk", "cut", "scratch", "scratchcells"]
STEPS1, STEPS2 = 100000, 300000
def vis(arm): return GROW[arm][0] if arm in GROW else 1.


# --- размеры и бюджет ---------------------------------------------------------------------------------------------------------------
def n_kid(IN, H, K_=0): return so.nparams(IN, H, K_)
def n_cell(IN, H): return so.nparams(IN, H, 0) + H * M_SIG + M_SIG
def added_cells(): return 3 * (IN_CELL - IN_A) * H_A + H_A * M_SIG + M_SIG + n_cell(IN_CELL, H_B)       # вход сигнала и «кто я» в A, выход сигнала A, клетка B
def added_talk(hb): return 3 * (IN_TALK - IN_A) * H_A + H_A * K + K + n_kid(IN_TALK, hb, K)                 # вход символа и «кто я» в A, речь A, собеседник B
def added_grow(n): return n_kid(IN_SOLO, H_A + n) - n_kid(IN_A, H_A)


def sizes():
    """Δ — добавлено у cells; рост: наименьшее n с added_grow(n) ≥ Δ; язык: наименьший H_B с added_talk ≥ Δ."""
    d = added_cells(); n = 1
    while added_grow(n) < d: n += 1
    hb = 2
    while added_talk(hb) < d: hb += 1
    return dict(delta=d, n_new=n, H_grow=H_A + n, H_talkB=hb, base=n_kid(IN_A, H_A), added_grow=added_grow(n), added_talk=added_talk(hb),
                added_see=added_grow(0))


# --- данные -------------------------------------------------------------------------------------------------------------------------
def data(rng, n, which, nd=None):
    """Как data в kid/social.py: kid2.batch, цифры от старшей. which — "old" (задачи 0..7) или "new" (8..15)."""
    ti = rng.integers(0, len(OLD), n) + (0 if which == "old" else len(OLD))
    X, Y = kid2.batch(rng, [FAMS[i] for i in ti], nd=nd)
    return X[::-1, :, :D].argmax(2), X[::-1, :, D:2 * D].argmax(2), ti, Y


def tests_new():
    """Те же мерные наборы, что у SOCIAL и лестницы (tests(12345) в kid/social.py); номер задачи сдвинут на 8."""
    return [([(a, b, ti + len(OLD), y) for a, b, ti, y in ins], (oo[0], oo[1], oo[2] + len(OLD), oo[3])) for ins, oo in so.tests()]


def tests_old(seed=12346):
    """Старые задачи: по задаче — длины 1–7 ровно (по 40 примеров) и 10 цифр (200), как tests() в kid/social.py."""
    r = np.random.default_rng(seed); out = []
    for i in range(len(OLD)):
        ins = []
        for T in range(1, so.TRAIN_D + 1):
            X, Y = kid2.batch(r, [FAMS[i]] * 40, nd=T); ins.append((X[::-1, :, :D].argmax(2), X[::-1, :, D:2 * D].argmax(2), np.full(40, i), Y))
        X, Y = kid2.batch(r, [FAMS[i]] * 200, nd=so.OOD_D); out.append((ins, (X[::-1, :, :D].argmax(2), X[::-1, :, D:2 * D].argmax(2), np.full(200, i), Y)))
    return out


def bview(b, v, rng):
    """Что выросший мозг видит из b на обучении: цифра с вероятностью v, иначе «не видно» (D). Равномерные числа потока [сид, 8] берутся
    одинаково при любом v (по пачке на шаг), поэтому маски ветвей роста одного сида вложены по v."""
    if v >= 1: return b
    if v <= 0: return np.full_like(b, D)
    return np.where(rng.random(b.shape) < v, b, D)


def eval_mask(b, v, task, r):
    """Маска видимости на проверке (по проверке кода до запуска: прежде одна маска на форму набора — одна у всех задач, она оказалась
    труднее номинала): свои равномерные числа на каждую пару «задача × длина» и повтор r — поток [7, задача, длина, r]; цифра видна,
    если число < v, поэтому маски вложены по v. Одни и те же для всех сидов и точек кривой."""
    return np.random.default_rng([7, int(task), int(b.shape[0]), int(r)]).random(b.shape) < v


# --- рост и новые входы ------------------------------------------------------------------------------------------------------------
def reset_adam(k):
    k.m = {key: np.zeros_like(v) for key, v in k.p.items()}; k.v = {key: np.zeros_like(v) for key, v in k.p.items()}; k.t = 0


def sha(k):
    """Отпечаток весов (детство одно у всех ветвей сида)."""
    h = hashlib.sha256()
    for key in sorted(k.p): h.update(key.encode()); h.update(np.ascontiguousarray(k.p[key]).tobytes())
    return h.hexdigest()[:16]


def grow(A, n_new, extra_in, rng, pad="zero"):
    """A (IN, H) → (IN + extra_in, H + n_new). Входы новых нейронов — N(0, IN'^−½), рекуррентные входы от всех нейронов — N(0, H'^−½)
    (столбцы приёмников, порядок розыгрыша Wz, Wr, Wn, Uz, Ur, Un). pad="zero": новые входы в старые нейроны, выходы новых нейронов к старым
    нейронам (строки U) и в ответ (строки Wo) — нули, функция сохраняется. pad="rand" (random pad): после тех же розыгрышей они случайные —
    N(0, IN'^−½) и N(0, H'^−½), как у свежей сети размера роста. Моменты Adam и счётчик — нули."""
    p = A.p; IN, H = p["Wz"].shape; IN2, H2 = IN + extra_in, H + n_new; q = {}
    R = {k: rng.normal(0, IN2 ** -.5, (IN2, n_new)) for k in ("Wz", "Wr", "Wn")}
    R.update({k: rng.normal(0, H2 ** -.5, (H2, n_new)) for k in ("Uz", "Ur", "Un")})
    if pad == "rand":
        Pi = {k: rng.normal(0, IN2 ** -.5, (extra_in, H)) for k in ("Wz", "Wr", "Wn")}
        Pu = {k: rng.normal(0, H2 ** -.5, (n_new, H)) for k in ("Uz", "Ur", "Un")}; Po = rng.normal(0, H2 ** -.5, (n_new, C))
    else: assert pad == "zero"
    for k in ("Wz", "Wr", "Wn"):  # строки — входы, столбцы — нейроны
        w = np.zeros((IN2, H2), np.float32); w[:IN, :H] = p[k]; w[:, H:] = R[k]
        if pad == "rand": w[IN:, :H] = Pi[k]
        q[k] = w
    for k in ("Uz", "Ur", "Un"):  # строки — источник, столбцы — приёмник
        u = np.zeros((H2, H2), np.float32); u[:H, :H] = p[k]; u[:, H:] = R[k]
        if pad == "rand": u[H:, :H] = Pu[k]
        q[k] = u
    for k in ("bz", "br", "bn"): q[k] = np.concatenate([p[k], np.zeros(n_new, np.float32)])
    q["Wo"] = np.concatenate([p["Wo"], Po if pad == "rand" else np.zeros((n_new, C))]); q["bo"] = p["bo"].copy()
    A.p = {k: q[k].astype(np.float32) for k in p}; A.H = H2; reset_adam(A)


def add_inputs(A, extra_in):
    """Новые входы A (сигнал или символ партнёра, «кто я») — нулевые строки: функция A сохраняется."""
    for k in ("Wz", "Wr", "Wn"): A.p[k] = np.concatenate([A.p[k], np.zeros((extra_in, A.H), np.float32)], 0)


def new_cell(rng, IN, H):
    """Клетка как Cell в kid/levels.py, но с входом IN: GRU + выход сигнала Wc (H × m), bc (Wc — из того же потока после GRU)."""
    c = Kid(rng, IN, H, 0); c.p.update(Wc=rng.normal(0, H ** -.5, (H, M_SIG)).astype(np.float32), bc=np.zeros(M_SIG, np.float32)); reset_adam(c); return c


# --- проходы ------------------------------------------------------------------------------------------------------------------------
def solo_fwd(S, a, b, ti, v, rng, see_b=True, mask=None):
    """Один мозг: шаги 0..T (T — «дослушать»). see_b — есть ли вход b (у A в детстве — нет). mask — маска видимости на проверке (иначе bview)."""
    T, n = a.shape; task = onehot(ti, NT); hs = [np.zeros((n, S.H), np.float32)]; cs = []
    bv = (np.where(mask, b, D) if mask is not None else bview(b, v, rng)) if see_b else None
    for t in range(T + 1):
        parts = [onehot(a[t], D) if t < T else np.zeros((n, D), np.float32), task]
        if see_b: parts.append(onehot(bv[t], D + 1) if t < T else np.zeros((n, D + 1), np.float32))
        h, c = S.cell(np.concatenate(parts, 1), hs[-1]); hs.append(h); cs.append(c)
    return dict(c=cs, hs=hs, P=S.answer(hs[-1]))


def cells_fwd(cA, cB, a, b, ti, mute=False):
    """Как cells_forward в kid/levels.py, вход клетки — IN_CELL (код задачи на 16). Возвращает состояния, логиты A и B, ответ организма
    (среднее логитов). mute — (только на проверке) обе клетки слышат нули."""
    T, n = a.shape; task = onehot(ti, NT); st = {}; z = np.zeros((n, M_SIG), np.float32)
    for w, c in (("A", cA), ("B", cB)): st[w] = dict(hs=[np.zeros((n, c.H), np.float32)], c=[], sg=[])
    heard = {"A": z, "B": z}
    for t in range(T + 1):
        for w, c, own in (("A", cA, a), ("B", cB, b)):
            x = np.concatenate([onehot(own[t], D) if t < T else np.zeros((n, D), np.float32), task, heard[w], np.full((n, 1), float(w == "B"), np.float32)], 1)
            h, cache = c.cell(x, st[w]["hs"][-1]); st[w]["hs"].append(h); st[w]["c"].append(cache)
        if t < T:
            for w, c in (("A", cA), ("B", cB)): st[w]["sg"].append(np.tanh(st[w]["hs"][-1] @ c.p["Wc"] + c.p["bc"]))
            heard = {"A": z if mute else st["B"]["sg"][-1], "B": z if mute else st["A"]["sg"][-1]}
    lg = {w: st[w]["hs"][-1] @ c.p["Wo"] + c.p["bo"] for w, c in (("A", cA), ("B", cB))}
    return st, lg, Kid.soft((lg["A"] + lg["B"]) / 2)


def cells_bwd(cA, cB, st, dlogit):
    """Как cells_backward в kid/levels.py; срез сигнала во входе — D + NT .. D + NT + M_SIG."""
    g = {w: {k: np.zeros_like(v) for k, v in c.p.items()} for w, c in (("A", cA), ("B", cB))}; cell = {"A": cA, "B": cB}; other = {"A": "B", "B": "A"}
    T1 = len(st["A"]["c"]); dh = {}
    for w in "AB":
        c = cell[w]; hl = st[w]["hs"][-1]; g[w]["Wo"] += hl.T @ (dlogit / 2); g[w]["bo"] += (dlogit / 2).sum(0); dh[w] = (dlogit / 2) @ c.p["Wo"].T
    sl = slice(D + NT, D + NT + M_SIG)
    for t in range(T1 - 1, -1, -1):
        dx = {}
        for w in "AB": dx[w], dh[w] = lv.step_back(cell[w].p, st[w]["c"][t], dh[w], g[w])
        if t >= 1:  # сигнал партнёра, услышанный на шаге t, отправлен после шага t − 1 из состояния hs[t]
            for w in "AB":
                o = other[w]; c = cell[o]; sgo = st[o]["sg"][t - 1]; dpre = dx[w][:, sl] * (1 - sgo * sgo)
                g[o]["Wc"] += st[o]["hs"][t].T @ dpre; g[o]["bc"] += dpre.sum(0); dh[o] = dh[o] + dpre @ c.p["Wc"].T
    return g


def talk_fwd(A, Bk, a, b, ti, mode, rng, greedy=False):
    """Как pair_episode в kid/social.py, вход — IN_TALK (код задачи на 16). mode: talk, cut."""
    T, n = a.shape; task = onehot(ti, NT)
    out = {w: dict(c=[], hs=[np.zeros((n, k.H), np.float32)], Q=[], s=[]) for w, k in (("A", A), ("B", Bk))}
    heardA = heardB = np.full(n, K)
    for t in range(T + 1):
        for w, k, own, heard in (("A", A, a, heardA), ("B", Bk, b, heardB)):
            if mode == "cut": heard = np.full(n, K)
            x = np.concatenate([onehot(own[t], D) if t < T else np.zeros((n, D), np.float32), task, onehot(heard, K + 1), np.full((n, 1), float(w == "B"), np.float32)], 1)
            h, c = k.cell(x, out[w]["hs"][-1]); out[w]["hs"].append(h); out[w]["c"].append(c)
        if t < T:
            for w, k in (("A", A), ("B", Bk)):
                Q = k.speak(out[w]["hs"][-1]); out[w]["Q"].append(Q)
                s = Q.argmax(1) if greedy else (rng.random((n, 1)) > Q.cumsum(1)).sum(1).clip(0, K - 1); out[w]["s"].append(s)
            heardA, heardB = out["B"]["s"][-1], out["A"]["s"][-1]
    for w, k in (("A", A), ("B", Bk)): out[w]["P"] = k.answer(out[w]["hs"][-1])
    return out


# --- сборка ветви и обучение -----------------------------------------------------------------------------------------------------
def child_step(A, rng):
    a, b, ti, y = data(rng, so.B, "old"); o = solo_fwd(A, a, b, ti, 0., None, see_b=False); n = len(y)
    A.adam(A.backward(o["c"], o["hs"], (o["P"] - onehot(y, C)) / n, [None] * len(o["c"]))); return float((o["P"].argmax(1) == y).mean())


def childhood(seed, steps, every, log=None):
    """A учит старые задачи; возвращает A и кривую детства (точность A на старых задачах)."""
    A = Kid(np.random.default_rng([seed, 2]), IN_A, H_A, 0); rng = np.random.default_rng([seed, 1]); TO = tests_old(); curve = []; acc = []
    for step in range(1, steps + 1):
        acc.append(child_step(A, rng))
        if step % every == 0 or step == steps:
            ev = eval_old("child", {"A": A}, TO); curve.append({"step": step, "train_acc": float(np.mean(acc[-every:])), **ev})
            if log: log(f"детство {step} old {np.mean(ev['old_in']):.3f}")
    return A, curve


def build(arm, seed, A):
    """Ветвь новых уроков из A (у scratch и scratchcells A нет). Возвращает словарь сетей."""
    sz = sizes(); r = lambda j: np.random.default_rng([seed, j])
    if arm in GROW:
        _, neurons, pad = GROW[arm]; grow(A, sz["n_new"] if neurons else 0, IN_SOLO - IN_A, r(6), pad); return {"S": A}
    if arm == "scratch": return {"S": Kid(r(4), IN_SOLO, sz["H_grow"], 0)}
    if arm == "scratchcells": return {"A": new_cell(r(4), IN_CELL, H_A), "B": new_cell(r(3), IN_CELL, H_B)}
    if arm in ("cells", "cellscut"):
        add_inputs(A, IN_CELL - IN_A); A.p.update(Wc=r(6).normal(0, A.H ** -.5, (A.H, M_SIG)).astype(np.float32), bc=np.zeros(M_SIG, np.float32))
        B = new_cell(r(3), IN_CELL, H_B)
        if arm == "cellscut":  # те же веса GRU, что у cells того же сида; выход сигнала — нули навсегда
            for c in (A, B): c.p["Wc"][:] = 0; c.p["bc"][:] = 0
        reset_adam(A); return {"A": A, "B": B}
    if arm in TALK:
        add_inputs(A, IN_TALK - IN_A); A.K = K; A.p.update(Ws=r(6).normal(0, A.H ** -.5, (A.H, K)).astype(np.float32), bs=np.zeros(K, np.float32)); reset_adam(A)
        return {"A": A, "B": Kid(r(3), IN_TALK, sz["H_talkB"], K)}
    raise ValueError(arm)


def train_step(arm, nets, base, rng, rs, rv):
    a, b, ti, y = data(rng, so.B, "new"); n = len(y); ey = onehot(y, C)
    if "S" in nets:
        S = nets["S"]; o = solo_fwd(S, a, b, ti, vis(arm), rv); S.adam(S.backward(o["c"], o["hs"], (o["P"] - ey) / n, [None] * len(o["c"])))
        return float((o["P"].argmax(1) == y).mean())
    if arm in CELLS:
        cA, cB = nets["A"], nets["B"]; st, lg, P = cells_fwd(cA, cB, a, b, ti); g = cells_bwd(cA, cB, st, (P - ey) / n)
        if arm == "cellscut":  # сигнал заморожен: Adam с нулевым градиентом оставляет Wc, bc нулями
            for w in "AB": g[w]["Wc"][:] = 0; g[w]["bc"][:] = 0
        cA.adam(lv.clip(g["A"])); cB.adam(lv.clip(g["B"])); return float((P.argmax(1) == y).mean())
    A, Bk = nets["A"], nets["B"]; o = talk_fwd(A, Bk, a, b, ti, arm, rs)
    lp = {w: np.log(o[w]["P"][np.arange(n), y] + 1e-12) for w in "AB"}; gs = {}
    for w, k, partner in (("A", A, "B"), ("B", Bk, "A")):  # как train_step в kid/social.py: награда за речь — успех партнёра минус бегущее среднее по задаче
        adv = lp[partner] - base[w][ti]
        for j in np.unique(ti): base[w][j] = so.EMA * base[w][j] + (1 - so.EMA) * lp[partner][ti == j].mean()
        dQ = []
        for Q, s in zip(o[w]["Q"], o[w]["s"]):
            Hq = -(Q * np.log(Q + 1e-12)).sum(1, keepdims=True); dQ.append((adv[:, None] * (Q - onehot(s, K)) + so.BETA * Q * (np.log(Q + 1e-12) + Hq)) / n)
        dQ.append(None); gs[w] = k.backward(o[w]["c"], o[w]["hs"], (o[w]["P"] - ey) / n, dQ)
    A.adam(gs["A"]); Bk.adam(gs["B"])
    return float(np.mean([(o[w]["P"].argmax(1) == y).mean() for w in "AB"]))


# --- меры --------------------------------------------------------------------------------------------------------------------------
def answers(arm, nets, a, b, ti, r=0):
    """Ответы на проверке: {мера: вероятности}. Один мозг — "grp" (маска видимости — повтор r); клетки — "grp" (организм), "A" и "B" (логиты
    каждой), "mute" (организм, обе клетки слышат нули); talk и cut — "A" и "B" (группа — среднее их точностей), "joint" — общий ответ пары
    на проверке (argmax суммы log P, как в kid/levels.py; по проверке кода до запуска), у talk ещё "cutA", "cutB" — канал перерезан на проверке."""
    if "S" in nets:
        v = vis(arm); m = eval_mask(b, v, ti[0], r) if 0 < v < 1 else None
        return {"grp": solo_fwd(nets["S"], a, b, ti, v, None, mask=m)["P"]}
    if arm in CELLS:
        _, lg, P = cells_fwd(nets["A"], nets["B"], a, b, ti); _, _, Pm = cells_fwd(nets["A"], nets["B"], a, b, ti, mute=True)
        return {"grp": P, "A": Kid.soft(lg["A"]), "B": Kid.soft(lg["B"]), "mute": Pm}
    o = talk_fwd(nets["A"], nets["B"], a, b, ti, arm, np.random.default_rng(7), greedy=True); res = {"A": o["A"]["P"], "B": o["B"]["P"]}
    res["joint"] = Kid.soft(np.log(o["A"]["P"] + 1e-12) + np.log(o["B"]["P"] + 1e-12))
    if arm == "talk": oc = talk_fwd(nets["A"], nets["B"], a, b, ti, "cut", np.random.default_rng(7), greedy=True); res["cutA"], res["cutB"] = oc["A"]["P"], oc["B"]["P"]
    return res


def acc_of(res, y):
    """Точности мер; у talk и cut группа — среднее двух (как kid/social.py), канал перерезан на проверке — тоже среднее двух."""
    hit = lambda P: float((P.argmax(1) == y).mean()); out = {k: hit(P) for k, P in res.items()}
    if "grp" not in out: out["grp"] = (out["A"] + out["B"]) / 2
    if "cutA" in out: out["cut"] = (out.pop("cutA") + out.pop("cutB")) / 2
    return out


def reps(arm): return R_EVAL if 0 < vis(arm) < 1 else 1


def evaluate(arm, nets, TN, TO):
    """Новые задачи — по задаче: new_in (длины 1–7 вместе), new_ood (10 цифр); с суффиксом — части (_A, _B, _mute, _cut, _joint).
    new_len — точность по задаче и длине 1–7. У роста при 0 < v < 1 — среднее по R_EVAL маскам; new_len_full — [верных, всего] на примерах,
    где видны все цифры b (по задаче и длине, по всем маскам). Старые — eval_old."""
    res = {}; R = reps(arm); lens = [[0.] * so.TRAIN_D for _ in TN]; full = [[[0, 0] for _ in range(so.TRAIN_D)] for _ in TN]
    for j, (ins, oo) in enumerate(TN):
        for part, sets in (("new_in", ins), ("new_ood", [oo])):
            tot = {}; n = 0
            for a, b, ti, y in sets:
                for r in range(R):
                    ans = answers(arm, nets, a, b, ti, r); acc = acc_of(ans, y)
                    for k, x in acc.items(): tot[k] = tot.get(k, 0.) + x * len(y) / R
                    if part == "new_in":
                        lens[j][a.shape[0] - 1] += acc["grp"] / R
                        if R > 1:
                            hit = ans["grp"].argmax(1) == y; f = eval_mask(b, vis(arm), ti[0], r).all(0)
                            full[j][a.shape[0] - 1][0] += int(hit[f].sum()); full[j][a.shape[0] - 1][1] += int(f.sum())
                n += len(y)
            for k, x in tot.items(): res.setdefault(part if k == "grp" else f"{part}_{k}", []).append(x / n)
    res["new_len"] = [[round(x, 6) for x in row] for row in lens]
    if R > 1: res["new_len_full"] = full
    res.update(eval_old(arm, nets, TO)); return res


def old_answer(arm, nets, a, b, ti, r=0):
    """Ответ старого малыша A на старой задаче: в детстве — A; выросший — весь мозг (видит b, как учился); клетки — логиты клетки A;
    собеседники — ответ A (в режиме своей ветви). У scratch и scratchcells детства нет — их число только для сравнения."""
    if arm == "child": return solo_fwd(nets["A"], a, b, ti, 0., None, see_b=False)["P"]
    if "S" in nets: return answers(arm, nets, a, b, ti, r)["grp"]
    if arm in CELLS: return Kid.soft(cells_fwd(nets["A"], nets["B"], a, b, ti)[1]["A"])
    return talk_fwd(nets["A"], nets["B"], a, b, ti, arm, np.random.default_rng(7), greedy=True)["A"]["P"]


def eval_old(arm, nets, TO):
    """Старые задачи: old_in (длины 1–7), old_ood (10 цифр); у роста при 0 < v < 1 — среднее по R_EVAL маскам."""
    res = {}; R = reps(arm) if arm != "child" else 1
    for ins, oo in TO:
        for part, sets in (("old_in", ins), ("old_ood", [oo])):
            c = n = 0
            for a, b, ti, y in sets:
                for r in range(R): c += int((old_answer(arm, nets, a, b, ti, r).argmax(1) == y).sum()) / R
                n += len(y)
            res.setdefault(part, []).append(c / n)
    return res


def preserve(arm, nets, A0, TO):
    """Сохранилась ли функция A при сборке (по проверке кода до запуска): наибольшее |ΔP| ответа на старых задачах против A в конце
    детства и число смен ответа (argmax) — по всем старым мерным наборам (маска — повтор 0)."""
    dp = 0.; flips = 0
    for ins, oo in TO:
        for a, b, ti, y in ins + [oo]:
            P0 = old_answer("child", {"A": A0}, a, b, ti); P1 = old_answer(arm, nets, a, b, ti)
            dp = max(dp, float(np.abs(P1 - P0).max())); flips += int((P1.argmax(1) != P0.argmax(1)).sum())
    return {"maxdp": dp, "flips": flips}


def cpu():
    try: return next(l.split(":", 1)[1].strip() for l in open("/proc/cpuinfo") if l.startswith("model name"))
    except Exception: return None


def nparams_arm(nets):
    return int(sum(v.size for k in ("S", "A", "B") if k in nets for v in nets[k].p.values()))


def run(arm, seed, steps1, steps2, out, every=10000, kid=None):
    """Одна ветвь одного сида. kid — готовое детство (A, кривая) из run_seed; иначе детство считается здесь."""
    assert arm in ARMS; t0 = time.time(); log = lambda s: print(arm, seed, s, flush=True); TN, TO = tests_new(), tests_old()
    if arm in ("scratch", "scratchcells"): A, child, csha = None, [], None
    else:
        A, child = (copy.deepcopy(kid[0]), kid[1]) if kid is not None else childhood(seed, steps1, every, log); csha = sha(A)
    A0 = copy.deepcopy(A); nets = build(arm, seed, A); pres = preserve(arm, nets, A0, TO) if A0 is not None else None
    rng, rs, rv = np.random.default_rng([seed, 11]), np.random.default_rng([seed, 5]), np.random.default_rng([seed, 8])
    base = {w: np.zeros(NT) for w in "AB"}; curve = [{"step": 0, **evaluate(arm, nets, TN, TO)}]; acc = []
    for step in range(1, steps2 + 1):
        acc.append(train_step(arm, nets, base, rng, rs, rv))
        if step % every == 0 or step == steps2:
            ev = evaluate(arm, nets, TN, TO); curve.append({"step": step, "train_acc": float(np.mean(acc[-every:])), "sec": round(time.time() - t0, 1), **ev})
            log(f"{step} new {np.mean(ev['new_in']):.3f} ood {np.mean(ev['new_ood']):.3f} old {np.mean(ev['old_in']):.3f}" +
                "".join(f" {k[7:]} {np.mean(ev[k]):.3f}" for k in ("new_in_mute", "new_in_cut", "new_in_A", "new_in_B") if k in ev))
    info = {"arm": arm, "seed": seed, "v": vis(arm), "steps1": 0 if A is None else steps1, "steps2": steps2, "H_A": H_A, **sizes(),
            "params": nparams_arm(nets), "child_sha": csha, "preserve": pres, "reps": reps(arm), "cpu": cpu(), "numpy": np.__version__,
            "old": OLD, "new": NEW, "child": child, "curve": curve}
    json.dump(info, open(os.path.join(out, f"{arm}_s{seed}.json"), "w"), ensure_ascii=False)
    return info


def run_seed(seed, arms, steps1, steps2, out, every=10000, par=1):
    """Все ветви одного сида в одном задании (по проверке кода до запуска: «бит в бит» обещать только на одной машине, ERRORS № 406):
    детство считается один раз и раздаётся ветвям; ветви — по par одновременно."""
    kid = childhood(seed, steps1, every, lambda s: print("сид", seed, s, flush=True)) if any(not a.startswith("scratch") for a in arms) else None
    jobs = [(a, seed, steps1, steps2, out, every, None if a.startswith("scratch") else kid) for a in arms]
    if par > 1:
        from multiprocessing import Pool
        with Pool(par) as pool: pool.starmap(run, jobs)
    else:
        for j in jobs: run(*j)


if __name__ == "__main__":
    arm, s0, s1, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    st1 = int(sys.argv[5]) if len(sys.argv) > 5 else STEPS1; st2 = int(sys.argv[6]) if len(sys.argv) > 6 else STEPS2
    assert arm in ARMS or arm == "all"
    os.makedirs(out, exist_ok=True); par = int(os.environ.get("LAB_PAR", 1)); every = int(os.environ.get("SOC_EVERY", 10000)); seeds = list(range(s0, s1 + 1))
    if arm == "all":  # все ветви сида в одном задании, детство одно
        for s in seeds: run_seed(s, ARMS, st1, st2, out, every, par)
    elif par > 1:
        from multiprocessing import Pool
        with Pool(par) as pool: pool.starmap(run, [(arm, s, st1, st2, out, every) for s in seeds])
    else:
        for s in seeds: run(arm, s, st1, st2, out, every)
