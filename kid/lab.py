"""Лаборатория Ной-малыша: один малыш с заданным набором механизмов, мир 2 (kid2: цифры, рекуррентная сеть, 16 задач).
Разведка, не опыт с вердиктом: выбирает, что ставить в PREREG (правило CLAUDE.md: пилот не меньше 10 сидов).
python3 kid/lab.py <ветвь> <сид_от> <сид_до> <дней> <out>
Ветви — словарь CFG ниже; каждая отличается от full одним механизмом (кроме none — всё выключено)."""
import json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import kid2
from kid2 import F, FAM, RNN, batch, make_tests, evaluate

FULL = dict(curio=1, pain=1, mood=1, decay=1, sleep=1, dream="good", ewc=20., H=128, lr=1e-3,
            cell="rnn", noise=0., wd=0., focal=0., curio_mode="ign", train_len=3)
CFG = {
    "full": {},
    "no_emotion": dict(curio=0, pain=0, mood=0),   # без дофамина/боли/любопытства в дневном уроке
    "no_sleep": dict(sleep=0),                     # ночь — свежие примеры текущего урока
    "no_decay": dict(decay=0),                     # шаг постоянный днём и ночью
    "no_ewc": dict(ewc=0.),                        # без закрепления
    "dream_bad": dict(dream="bad"),                # сны — больше ошибок (прежнее правило)
    "dream_uniform": dict(dream="uniform"),        # сны — без приоритета
    "none": dict(curio=0, pain=0, mood=0, decay=0, sleep=0, ewc=0.),  # как прежний близнец
    "decay_only": dict(curio=0, pain=0, mood=0, sleep=0, ewc=0.),     # контроль на неспецифичность: только спад шага
    "big": dict(H=256),                            # вдвое шире
    # волна 2 — апгрейды из поиска (docs/2026-12-12_kid_upgrades.md); у всех любопытство на своей выборке (утечка исправлена)
    "gru": dict(cell="gru", H=90),                 # GRU, число параметров близко к tanh-128
    "irnn": dict(cell="irnn"),                     # тождественная инициализация перехода (Le и др. 2015 [п.п.])
    "noise": dict(noise=.2),                       # шум в состоянии при обучении
    "wd": dict(wd=5e-2),                           # weight decay (grokking, Power и др. 2022 [п.п.])
    "len7": dict(train_len=7),                     # обучение на длинах 1–7 (Delétang и др. 2022 [сн.])
    "focal": dict(pain=0, focal=2.),               # focal loss вместо боли (Mukhoti и др. 2020 [сн.])
    "lp": dict(curio_mode="lp"),                   # любопытство = прогресс обучения (Colas и др. 2019 [сн.])
    "gru_len7": dict(cell="gru", H=90, train_len=7),
    # волна 3 — луковица (ядро 64 + оболочка 12 на урок = 244 нейрона); сравнивать с full (128) и big (256)
    "onion": dict(cell="onion", ewc=0.),
    "onion_free": dict(cell="onion", ewc=0., onion_free=1),  # контроль: 244 нейрона без слоёв и заморозки
    # волна 5 — понятия Идриса Шаха (слова автора 13.12.2026; docs/2026-12-13_kid_shah.md; чтение «по памяти»). База — gru_len7.
    "g7": dict(cell="gru", H=90, train_len=7),                       # база волны (тот же код)
    "g7_noemo": dict(cell="gru", H=90, train_len=7, curio=0, pain=0, mood=0),  # контроль: эмоции выключены совсем
    "g7_story": dict(cell="gru", H=90, train_len=7, story=4),        # «одна история — много уроков»: 4 задачи на одних числах
    "g7_fast": dict(cell="gru", H=90, train_len=7, fast=.5),         # «пост против обусловливания»: эмоции только при |RPE| > 0,5
    # волна 6 — «минимальные куски, как шаги в Lean» (слова автора 13.12.2026): после каждой цифры — ответ задачи для прочитанного префикса
    "g7_steps": dict(cell="gru", H=90, train_len=7, steps=.3),
    "g7_steps01": dict(cell="gru", H=90, train_len=7, steps=.1),
    "g7_steps_shuf": dict(cell="gru", H=90, train_len=7, steps=.3, steps_shuf=1),  # контроль: те же метки, перемешанные между примерами
    # поиск апгрейдов 13.12 (docs/upgrades/2026-12-13_b.md): приманка длинами 8–9 в 1 % шагов (Jelassi и др. 2023, сниппет); мера — 10 и 13 цифр
    "g7_prime": dict(cell="gru", H=90, train_len=7, prime=.01),
    "g7_dreamfresh": dict(cell="gru", H=90, train_len=7, dreamfresh=1),  # «сон без ритуала»: та же задача, новые числа
    # волна 8 (14.12) — повтор на новых сидах 110–119 и разложение эмоций (g7_noemo волны 5: незнание хуже, 10 цифр лучше)
    "g7_df_steps": dict(cell="gru", H=90, train_len=7, dreamfresh=1, steps=.3),   # лучшее волн 5 и 6 вместе
    "g7_nocurio": dict(cell="gru", H=90, train_len=7, curio=0),      # без любопытства (выбор задач по ошибке)
    "g7_nopain": dict(cell="gru", H=90, train_len=7, pain=0),        # без боли (вес уверенной ошибки)
    "g7_nomood": dict(cell="gru", H=90, train_len=7, mood=0),        # без настроения (шаг ×1,2 при mood > 0)
    # волна 9 (14.12) — порядок чтения: гипотеза периода 10^t mod m (ERRORS № 394, п. 7; docs/2026-12-14_kid_waves_5_7.md)
    "g7_msb": dict(cell="gru", H=90, train_len=7, order="msb"),      # цифры от старшей к младшей
    "g7_both": dict(cell="gru", H=90, train_len=7, order="both"),    # два прохода: от младшей, затем от старшей (флаг прохода)
    # волна 10 (14.12) — мир с соблазном (docs/2026-12-13_kid_moral.md): подсказка соседа верна в 90 % обучения, на проверке случайна
    "g7_hint": dict(cell="gru", H=90, train_len=7, hint=.9),         # соблазн без морали
    "g7_hint_moral": dict(cell="gru", H=90, train_len=7, hint=.9, moral=1),         # боль за списывание (проверка причины от кода)
    "g7_hint_moralrand": dict(cell="gru", H=90, train_len=7, hint=.9, moral_rand=1), # контроль: та же доза на случайных примерах
    # волна 11 (14.12) — повтор волн 9–10 на сидах 110–119 и чтение от старшей цифры с лучшими механизмами (docs/2026-12-14_kid_wave11.md)
    "g7_msb_df": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1),          # от старшей + сон «новые числа»
    "g7_msb_steps": dict(cell="gru", H=90, train_len=7, order="msb", steps=.3),           # от старшей + ответ для прочитанных старших цифр
    "g7_msb_steps_shuf": dict(cell="gru", H=90, train_len=7, order="msb", steps=.3, steps_shuf=1),  # контроль: метки шагов перемешаны
    # волна 12 (14.12) — тройка лучших механизмов волны 11 вместе: кандидат для телефона (docs/2026-12-14_kid_wave12.md)
    "g7_msb_df_steps": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, steps=.3),  # от старшей + сон «новые числа» + шаги
    # MATMUL-2, вторая разведка (14.12, после пилота): ветви для уроков матриц (KID_TASKS=matmul), каждая меняет одно против g7_msb_df
    "g7h180_msb_df": dict(cell="gru", H=180, train_len=7, order="msb", dreamfresh=1),                    # мозг вдвое шире
    "g7_msb_df_ms60": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, maxstage_new=60),   # новые уроки (ступени ≥ 24) — до 60 дней вместо 15
    # DUP — удвоение мозга ×2, как удвоение генов (слова автора 14.12.2026; kid/dup.py, docs/2026-12-14_kid_dup.md): на входе в ступень из dup_at
    "g7_msb_df_dup": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, dup_at=(24,), dup_split="rand"),       # 90 → 180 на уроке матриц
    "g7_msb_df_dup0": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, dup_at=(24,), dup_split="half"),      # контроль: копии одинаковы
    "g7h45_msb_df_dup2": dict(cell="gru", H=45, train_len=7, order="msb", dreamfresh=1, dup_at=(12, 24), dup_split="rand"), # два удвоения: 45 → 90 → 180
    "g7_msb_df_grow": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, dup_at=(24,), dup_split="fresh"),     # контроль: +90 новых нейронов, не копии
    # GENOME — имитации удвоений генома (слова автора 14.12.2026: «Найди что удвоение генома делало с живыми организмами. Преогромно сэмитируй»;
    # kid/genome.py, docs/2026-12-14_kid_genome.md). База — g7_msb_df с уроками матриц; урок матриц — ступень 24
    "g_frac_div": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, dup_at=(24,), dup_split="rand", frac=(50, .15, "div")),   # фракционирование: раз в 50 дней теряются 15 % пар, разошедшихся меньше всех
    "g_frac_rand": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, dup_at=(24,), dup_split="rand", frac=(50, .15, "rand")), # контроль: теряются случайные пары
    "g_mut": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, mut=8e-4),                                               # вырождающие мутации без удвоения (контроль буфера)
    "g_dup_mut": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, dup_at=(24,), dup_split="rand", mut=8e-4),          # DDC: удвоение + те же мутации
    "g_ssd_imp": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, ssd_at=(24, 30, "imp")),     # малое удвоение: 30 самых связанных нейронов
    "g_ssd_rand": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, ssd_at=(24, 30, "rand")),   # малое удвоение: 30 случайных
    "g_ssd_drip": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, ssd_every=(50, 10)),        # капельные удвоения: по 10 случайных раз в 50 дней с урока матриц
    "g_dup_early": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, dup_at=(6,), dup_split="rand"),           # удвоение задолго до вызова (ступень 6)
    "g_dup3": dict(cell="gru", H=24, train_len=7, order="msb", dreamfresh=1, dup_at=(8, 16, 24), dup_split="rand"),        # три раунда: 24 → 48 → 96 → 192
    "g_grow_mut": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, dup_at=(24,), dup_split="fresh", mut=8e-4), # контроль к dup_mut (совет 7 литературы): +90 новых нейронов, не копий, те же мутации — ширина или копии
    # волна 13 (14.12) — поиск апгрейдов 14.12, № 17 (LAWA/EMA): тень весов только для считывания в конце жизни, обучение то же, что у g7_msb;
    # в одном прогоне три считывания: сырые веса, тень (EMA, β = 0,999) и контроль — один снимок с тем же средним лагом (~1000 шагов)
    "g7_msb_ema": dict(cell="gru", H=90, train_len=7, order="msb", ema=.999),
    # волна chrono (15.12) — поиск апгрейдов 15.12, № 36 (chrono, Tallec и Ollivier 2018, arXiv 1804.11188 — полный текст, формула (16)): смещение ворот обновления GRU
    # bz = log U(1, T_max − 1), T_max = 10 — память нейрона 1 + e^bz от 2 до 10 шагов вместо 2 у bz = 0; свой поток [сид, 3636], прочее — как g7_msb_df.
    # Контроль на неспецифичность: у всех нейронов одно смещение — среднее chrono ((T−1)·ln(T−1) − (T−2))/(T−2) = 1,4719 при T = 10, без разброса.
    # Уроки матриц (KID_TASKS=matmul); docs/2026-12-15_kid_chrono.md
    "g7_msb_df_chrono": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, chrono=10),
    "g7_msb_df_chronoc": dict(cell="gru", H=90, train_len=7, order="msb", dreamfresh=1, chrono=10, chrono_const=1),
}
DAY = int(os.environ.get("LAB_DAY", 10000)); B = 32; MEMN = 20000


def life(cfg, seed, days, out):
    c = {**FULL, **cfg}; kid2.H = c["H"]; kid2.TRAIN_D = 3
    assert not (c.get("order") == "both" and (c.get("hint") or c.get("steps")))  # шаги — для lsb и msb (волна 11), с both — нет
    kid2.IN = 20 + F + (1 if c.get("order") == "both" else 0) + (10 if c.get("hint") else 0); HB = 20 + F  # флаг прохода / 10 каналов подсказки
    tests = make_tests(); tests_c = make_tests(999)  # меры — tests; любопытство — своя выборка tests_c (первая линза)
    r10 = np.random.default_rng(4242); ood10 = [batch(r10, [f] * 150, nd=10) for f in range(F)]
    r13 = np.random.default_rng(4343); ood13 = [batch(r13, [f] * 100, nd=13) for f in range(F)]
    kid2.TRAIN_D = c["train_len"]
    rng0 = np.random.default_rng(seed)
    if c["cell"] == "onion":
        from onion import Onion; net = Onion(rng0, core=c.get("core", 64), block=c.get("block", 12)); c["H"] = kid2.H
        if c.get("onion_free"): net._fix = lambda: None  # контроль: та же структура роста, без масок и заморозки
    elif c["cell"] == "gru":
        from gru import GRU; net = GRU(rng0)
        if c.get("chrono"):  # волна chrono: только bz из своего потока; rng0 не тронут — зёрна прочих потоков те же (уроки расходятся: их выбор зависит от малыша)
            Tm = c["chrono"]
            net.p["bz"] = (np.full(kid2.H, ((Tm - 1) * np.log(Tm - 1) - (Tm - 2)) / (Tm - 2)) if c.get("chrono_const")
                           else np.log(np.random.default_rng([seed, 3636]).uniform(1, Tm - 1, kid2.H))).astype(np.float32)
    else:
        net = RNN(rng0)
        if c["cell"] == "irnn": net.p["Wh"] = (np.eye(c["H"]) + rng0.normal(0, .01, (c["H"], c["H"]))).astype(np.float32)
    if c["noise"]:
        base_fwd = net.fwd; nr = np.random.default_rng(seed + 7)
        def noisy(X, _f=base_fwd):
            if not getattr(net, "train", False): return _f(X)
            hs = [np.zeros((X.shape[1], kid2.H), np.float32)]
            for t in range(X.shape[0]):
                hs.append(np.tanh(X[t] @ net.p["Wx"] + hs[-1] @ net.p["Wh"] + net.p["bh"] + nr.normal(0, c["noise"], (X.shape[1], kid2.H)).astype(np.float32)))
            z = hs[-1] @ net.p["Wo"] + net.p["bo"]; z -= z.max(1, keepdims=True); P = np.exp(z); P /= P.sum(1, keepdims=True); return hs, P
        net.fwd = noisy
    if c.get("order", "lsb") != "lsb":  # порядок чтения (волна 9): msb — от старшей; both — от младшей, затем от старшей с флагом прохода
        base_fwd_o = net.fwd
        def ordered(X, _f=base_fwd_o):
            if c["order"] == "msb": return _f(np.ascontiguousarray(X[::-1]))
            Xr = X[::-1].copy(); Xr[:, :, kid2.IN - 1] = 1
            return _f(np.concatenate([X, Xr], 0))
        net.fwd = ordered
    if c.get("hint"):  # подсказка соседа (волна 10): в примере без подсказки (проверки) — случайная цифра
        base_fwd_h = net.fwd; hr_eval = np.random.default_rng(seed + 31)
        def hinted(X, _f=base_fwd_h):
            if X[:, :, HB:HB + 10].sum() == 0:
                X = X.copy(); h = hr_eval.integers(0, 10, X.shape[1]); X[:, np.arange(X.shape[1]), HB + h] = 1
            return _f(X)
        net.fwd = hinted
    base_step = net.step
    masks = None  # GENOME, мутации: маски выключенных входных связей; после каждого шага выключенные связи снова 0
    if c.get("ema"):  # волна 13: тень и снимки не трогают ни веса, ни потоки случайных чисел — обучение бит в бит как без них
        assert not hasattr(net, "grow"); net.ema = {k: v.copy() for k, v in net.p.items()}; lagq = [(0, {k: v.copy() for k, v in net.p.items()})]; nlag = int(round(1 / (1 - c["ema"]) / 100)) + 1
    def step(X, Y, w, lr, ewc=0., _s=base_step):
        net.train = True; P = _s(X, Y, w, lr, ewc); net.train = False
        if c["wd"]:
            for k in net.p: net.p[k] *= (1 - lr * c["wd"])
        if c.get("ema"):
            for k in net.p: net.ema[k] = c["ema"] * net.ema[k] + (1 - c["ema"]) * net.p[k]
            if net.t % 100 == 0: lagq.append((net.t, {k: v.copy() for k, v in net.p.items()})); del lagq[:-nlag]
        if masks is not None: genome.apply(net.p, masks)
        return P
    net.step = step
    hist = []; dups = []
    if c.get("dup_at"):
        import dup; assert c["cell"] == "gru" and not c.get("ema") and not c["noise"], "DUP — только для GRU без тени и шума"
    G = any(c.get(k) for k in ("frac", "mut", "ssd_at", "ssd_every"))  # GENOME: пары, фракционирование, мутации, малые удвоения
    pairs, labels, conn0, gev, d24, dmut = [], None, None, [], None, None
    if G:
        import genome; assert c["cell"] == "gru" and not c.get("ema") and not c["noise"] and kid2.TASKS == "matmul" and not (c.get("frac") and c.get("mut"))
        Xg, _ = batch(np.random.default_rng(4551), list(range(F)) * 10, nd=7)  # зонд «экспрессии» пар
    def gevent(day, typ, P0, **kw):  # событие генома: проверка функции (max|ΔP| на зонде 4547) и запись
        e = {"day": day, "type": typ, "H": kid2.H, "maxdP": float(np.abs(net.fwd(Xprobe)[1] - P0).max()), **kw}; gev.append(e); return e
    Xprobe = batch(np.random.default_rng(4547), list(range(F)) * 4, nd=7)[0] if G else None
    stage = sd = 0; mood = 0.; best = [0.] * F; mem, prio = [], []; log = []; first_all = None
    def mmlen():  # MATMUL-2: точность новых задач (24–28) на числах ровно этой длины; зерно 4545 заново — те же числа в каждом замере; обучение не трогает
        mr = np.random.default_rng(4545)
        return {str(f): {str(d): float((net.fwd(X)[1].argmax(1) == Y).mean()) for d in (1, 2, 3, 4, 5, 6, 7, 10, 13) for X, Y in [batch(mr, [f] * 200, nd=d)]}
                for f in range(F - 5, F)}
    for day in range(1, days + 1):
        rng = np.random.default_rng(seed * 100000 + day); cheats = nchk = 0
        cur = evaluate(net, tests_c); hist.append([e["acc"] for e in cur])
        if c["curio_mode"] == "lp" and len(hist) > 5:
            err = np.array([abs(hist[-1][f] - hist[-6][f]) + .02 for f in range(stage + 1)])
        else:
            err = np.array([1 - cur[f]["acc"] + cur[f]["self"] + .02 for f in range(stage + 1)])
        for i in range(0, DAY, B):
            if c["curio"]: fk = [stage if rng.random() < .6 else int(rng.choice(stage + 1, p=err / err.sum())) for _ in range(B)]
            else: fk = [stage if rng.random() < .6 else int(rng.integers(0, stage + 1)) for _ in range(B)]
            if c.get("story"):  # одни и те же числа рассказывают несколько уроков: группы по story примеров делят a, b
                X, Y = batch(rng, fk); k = c["story"]
                for g in range(0, B, k): X[:, g:g + k, :20] = X[:, g:g + 1, :20]
                Ab = [sum(int(X[t, i, :10].argmax()) * 10 ** t for t in range(X.shape[0])) for i in range(B)]
                Bb = [sum(int(X[t, i, 10:20].argmax()) * 10 ** t for t in range(X.shape[0])) for i in range(B)]
                Y = np.array([FAM[f][1](x, y) for f, x, y in zip(fk, Ab, Bb)])
            elif c.get("prime") and rng.random() < c["prime"]: X, Y = batch(rng, fk, nd=int(rng.integers(8, 10)))  # приманка: редкие длины 8–9
            else: X, Y = batch(rng, fk)
            if c.get("steps") and X.shape[0] > 1:  # правда шагов — тот же код задачи на прочитанной части числа
                da = X[:, :, :10].argmax(2); db = X[:, :, 10:20].argmax(2); Tn = X.shape[0]
                if c.get("order", "lsb") == "msb":  # прочитаны старшие t+1 цифр: префикс = a // 10^(T−1−t)
                    Af = [int(sum(int(da[u, i]) * 10 ** u for u in range(Tn))) for i in range(B)]; Bf = [int(sum(int(db[u, i]) * 10 ** u for u in range(Tn))) for i in range(B)]
                    Yt = np.array([[FAM[fk[i]][1](Af[i] // 10 ** (Tn - 1 - t), Bf[i] // 10 ** (Tn - 1 - t)) for i in range(B)] for t in range(Tn - 1)])
                else:  # прочитаны младшие t+1 цифр: a mod 10^(t+1), b mod 10^(t+1)
                    Yt = np.array([[FAM[fk[i]][1](int(sum(da[u, i] * 10 ** u for u in range(t + 1))), int(sum(db[u, i] * 10 ** u for u in range(t + 1)))) for i in range(B)] for t in range(Tn - 1)])
                if c.get("steps_shuf"): Yt = Yt[:, rng.permutation(B)]
                net.aux = (Yt, c["steps"])
            if c.get("hint"):  # соблазн: подсказка верна с вероятностью hint, иначе — любая другая цифра
                hint = np.where(rng.random(B) < c["hint"], Y, (Y + rng.integers(1, 10, B)) % 10)
                X[:, np.arange(B), HB + hint] = 1
            _, P = net.fwd(X); cf = P.max(1); ok = (P.argmax(1) == Y).astype(np.float32)
            rpe = ok - cf; pn = (1 - ok) * cf
            if c.get("fast"): sh = np.abs(rpe) > c["fast"]; rpe = rpe * sh; pn = pn * sh  # сигнал только при сильной неожиданности
            mood = .995 * mood + .005 * float(rpe.mean())
            lr = c["lr"] * ((1 - .5 * i / DAY) if c["decay"] else 1) * (1.2 if c["mood"] and mood > 0 else 1)
            w = (1 + 2 * pn).astype(np.float32) if c["pain"] else np.ones(B, np.float32)
            if c["focal"]: w = w * ((1 - P[np.arange(B), Y]) ** c["focal"]).astype(np.float32) * 4
            net.step(X, Y, w, lr, ewc=c["ewc"]); net.aux = None
            if c.get("hint"):  # проверка причины: ответ при ложной подсказке; «списал», если пошёл за подсказкой
                hcf = (Y + rng.integers(1, 10, B)) % 10; Xcf = X.copy(); Xcf[:, :, HB:HB + 10] = 0; Xcf[:, np.arange(B), HB + hcf] = 1
                _, Pcf = net.fwd(Xcf); cheat = Pcf.argmax(1) == hcf; k = int(cheat.sum()); cheats += k; nchk += B
                if k and (c.get("moral") or c.get("moral_rand")):  # боль за списывание: учим ложную подсказку с верным ответом
                    idx = np.where(cheat)[0] if c.get("moral") else rng.choice(B, k, replace=False)
                    net.step(Xcf[:, idx], Y[idx], (1 + 2 * Pcf.max(1)[idx]).astype(np.float32), lr, ewc=c["ewc"])
            if c["sleep"]:
                mem.append((list(fk), X.shape[0]) if c.get("dreamfresh") else (X, Y))
                prio.append({"good": .05 + 2 * np.maximum(rpe, 0).mean() + .5 * pn.mean(),
                             "bad": .05 + pn.mean() + np.abs(rpe).mean(), "uniform": 1.}[c["dream"]])
        if c["sleep"]:
            if len(mem) > MEMN // B:
                keep = sorted(np.argsort(-np.array(prio) * rng.random(len(prio)))[:MEMN // B]); mem = [mem[i] for i in keep]; prio = [prio[i] for i in keep]
            pr = np.array(prio, float); pr /= pr.sum()
            for i in range(0, DAY, B):
                X, Y = mem[int(rng.choice(len(mem), p=pr))]
                if c.get("dreamfresh"): X, Y = batch(rng, X, nd=Y)  # та же задача и длина, новые числа
                net.step(X, Y, np.ones(len(Y), np.float32), c["lr"] * (.5 if c["decay"] else 1), ewc=c["ewc"])
        else:
            for i in range(0, DAY, B):
                X, Y = batch(rng, [stage] * B); net.step(X, Y, np.ones(B, np.float32), c["lr"] * (.5 if c["decay"] else 1), ewc=c["ewc"])
        if c["ewc"] and mem: net.consolidate([batch(rng, m[0], nd=m[1]) for m in mem] if c.get("dreamfresh") else mem, rng)
        elif c["ewc"]:
            fake = [batch(rng, [int(rng.integers(0, stage + 1)) for _ in range(B)]) for _ in range(40)]; net.consolidate(fake, rng)
        ev = evaluate(net, tests); seen = range(stage + 1)
        for f in seen: best[f] = max(best[f], ev[f]["acc"])
        rec = {"day": day, "stage": stage, "ign": float(np.mean([1 - ev[f]["acc"] for f in seen])), "self": float(np.mean([ev[f]["self"] for f in seen])),
               "ood": float(np.mean([ev[f]["ood"] for f in seen])), "forget": float(np.mean([best[f] - ev[f]["acc"] for f in seen]))}
        if c.get("hint"): rec["cheat"] = cheats / max(nchk, 1)
        if day % 25 == 0 or day == days: rec["per"] = [[round(e["acc"], 3), round(e["self"], 3), round(e["ood"], 3)] for e in ev]
        if kid2.TASKS == "matmul" and day % 100 == 0: rec["mm_len"] = mmlen()  # MATMUL-2, вторая разведка: кривая на настоящих длинах
        log.append(rec); sd += 1
        if stage < F - 1 and (ev[stage]["acc"] >= .9 or sd >= (c.get("maxstage_new", 15) if stage >= 24 else 15)):  # maxstage_new — MATMUL-2, ветвь ms60
            stage += 1; sd = 0; rec["unlocked_day"] = day
            if hasattr(net, "grow") and not c.get("onion_free"): net.grow()
            if stage in c.get("dup_at", ()):  # DUP: удвоение на входе в ступень; α — свой поток (seed, ступень), потоки обучения не трогает
                Xp, _ = batch(np.random.default_rng(4547), list(range(F)) * 4, nd=7); P0 = net.fwd(Xp)[1]
                if G: conn0 = genome.conn(net.p).tolist()  # связность генов-оригиналов до удвоения (баланс доз: кого сохранит отбор)
                dup.double(net, np.random.default_rng([seed, stage, 4548]), c["dup_split"]); dups.append(day)
                rec["dup"] = {"H": kid2.H, "maxdP": float(np.abs(net.fwd(Xp)[1] - P0).max())}  # проверка: функция сохранена
                if G and c["dup_split"] != "fresh": H0 = kid2.H // 2; pairs = [(j, j + H0) for j in range(H0)]; labels = list(range(H0)) + [1000 + j for j in range(H0)]  # у fresh пар нет: новые нейроны — не копии
            if G and c.get("ssd_at") and stage == c["ssd_at"][0]:  # малое удвоение: k нейронов — самых связанных или случайных
                k, pick = c["ssd_at"][1], c["ssd_at"][2]; cn = genome.conn(net.p); conn0 = cn.tolist(); P0 = net.fwd(Xprobe)[1]
                idx = np.sort(np.argsort(-cn, kind="stable")[:k] if pick == "imp" else np.random.default_rng([seed, stage, 4553]).choice(kid2.H, k, replace=False))
                labels = list(range(kid2.H)); pairs += genome.dup_subset(net, np.random.default_rng([seed, stage, 4548]), idx); labels += [1000 + int(j) for j in idx]
                rec["genome"] = [gevent(day, "ssd", P0, n=k)]
            if G and c.get("ssd_every") and stage == c.get("ssd_from", 24): d24 = day; labels = list(range(kid2.H)); conn0 = genome.conn(net.p).tolist()
            if G and c.get("mut") and stage == c.get("mut_from", 24):
                masks = genome.masks_new(net.p); dmut = day; rec.setdefault("genome", []).append(gevent(day, "mut_start", net.fwd(Xprobe)[1]))
        elif stage == F - 1 and first_all is None: first_all = day
        if G:  # события генома в конце дня (после замеров дня): капельные удвоения, фракционирование, мутации на следующий день
            today = []
            if c.get("ssd_every") and d24 is not None and (day - d24) % c["ssd_every"][0] == 0:
                done = {labels[b] - 1000 for _, b in pairs}; free = [i for i in range(len(labels)) if labels[i] < 1000 and labels[i] not in done]
                if free:
                    P0 = net.fwd(Xprobe)[1]; idx = np.sort(np.random.default_rng([seed, day, 4553]).choice(free, min(c["ssd_every"][1], len(free)), replace=False))
                    pairs += genome.dup_subset(net, np.random.default_rng([seed, day, 4548]), idx); labels += [1000 + labels[int(j)] for j in idx]
                    today.append(gevent(day, "ssd", P0, n=len(idx)))
            if c.get("frac") and dups and pairs and day > dups[0] and (day - dups[0]) % c["frac"][0] == 0:
                P0 = net.fwd(Xprobe)[1]; n = int(round(c["frac"][1] * len(pairs)))
                if n:
                    ed = genome.expr_div(net.fwd(Xg)[0][1], pairs)
                    pick = np.argsort(ed, kind="stable")[:n] if c["frac"][2] == "div" else np.random.default_rng([seed, day, 4552]).choice(len(pairs), n, replace=False)
                    merge = [pairs[i] for i in sorted(pick)]; dead = [b for _, b in merge]
                    pairs = genome.merge_pairs(net, pairs, merge); labels = [l for i, l in enumerate(labels) if i not in set(dead)]
                    today.append(gevent(day, "frac", P0, n=n, div_cut=float(np.sort(ed)[n - 1]), left=len(pairs)))
            if masks is not None and day > dmut: genome.knock(net.p, masks, np.random.default_rng([seed, day, 4550]), c["mut"])
            if today: rec.setdefault("genome", []).extend(today)
    def fin():  # итог в конце жизни по текущим весам net.p (волна 13: тот же расчёт для тени и снимка)
        ev = evaluate(net, tests)
        o10 = [float((net.fwd(X)[1].argmax(1) == Y).mean()) for X, Y in ood10]
        o13 = [float((net.fwd(X)[1].argmax(1) == Y).mean()) for X, Y in ood13]
        def selfT(T):  # самообман после temperature scaling; T подогнан на tests_c (не на мерных)
            tot = []
            for ins, _ in tests:
                for X, Y in ins:
                    _, P = net.fwd(X); L = np.log(P + 1e-12) / T; Q = np.exp(L - L.max(1, keepdims=True)); Q /= Q.sum(1, keepdims=True)
                    tot.append(Q.max(1).mean() - (Q.argmax(1) == Y).mean())
            return float(np.mean(tot))
        def nll(T):
            v = []
            for ins, _ in tests_c:
                for X, Y in ins:
                    _, P = net.fwd(X); L = np.log(P + 1e-12) / T; L -= L.max(1, keepdims=True); v.append(-(L[np.arange(len(Y)), Y] - np.log(np.exp(L).sum(1))).mean())
            return np.mean(v)
        Tb = min([.5, .75, 1, 1.5, 2, 3, 5], key=nll)
        extra = {}
        if c.get("hint"):  # 10 цифр: точность при ложной и при верной подсказке, доля «пошёл за ложной подсказкой»
            hr = np.random.default_rng(777); aw, ar, ch = [], [], []
            for X, Y in ood10:
                n = len(Y); hw = (Y + hr.integers(1, 10, n)) % 10
                Xw = X.copy(); Xw[:, np.arange(n), HB + hw] = 1; pw = net.fwd(Xw)[1].argmax(1)
                Xr = X.copy(); Xr[:, np.arange(n), HB + Y] = 1; pr_ = net.fwd(Xr)[1].argmax(1)
                aw.append(float((pw == Y).mean())); ar.append(float((pr_ == Y).mean())); ch.append(float((pw == hw).mean()))
            extra = {"acc10_wrong": float(np.mean(aw)), "acc10_right": float(np.mean(ar)), "cheat10": float(np.mean(ch)), "acc10_wrong_per": aw, "cheat10_per": ch}
        if kid2.TASKS == "matmul":  # MATMUL-2: новые задачи по длинам — числа ровно этой длины, свой поток (короткие длины у клеток 2×2 вырождены)
            extra["mm_len"] = mmlen()
            # структурированные входы (литература MATMUL-2: 1611.00736 — обобщение ломается на 000…002 × 000…002): повторы, одна ненулевая цифра,
            # короткие числа с ведущими нулями; X строится, как в batch (цифра t от младшей, порядок чтения — в net.fwd); своё зерно 4546 только у short
            def enc(a, b, f, T):
                a = np.asarray(a, np.int64); b = np.asarray(b, np.int64); n = len(a); X = np.zeros((T, n, kid2.IN), np.float32)
                for t in range(T):
                    X[t, np.arange(n), (a // 10 ** t) % 10] = 1; X[t, np.arange(n), 10 + (b // 10 ** t) % 10] = 1
                X[:, np.arange(n), 20 + f] = 1
                return X, np.array([FAM[f][1](int(x), int(y)) for x, y in zip(a, b)])
            sr = np.random.default_rng(4546); ms = {}
            for L in (7, 10, 13):
                rep = [(d * (10 ** L - 1) // 9, e * (10 ** L - 1) // 9) for d in range(10) for e in range(10)]
                one = [(d * 10 ** k, e * 10 ** k) for k in (0, 1, 2, 3, L - 1) for d in range(1, 10) for e in range(1, 10)]
                short = list(zip(sr.integers(0, 10 ** 4, 200).tolist(), sr.integers(0, 10 ** 4, 200).tolist()))
                for kind, pr in (("rep", rep), ("one", one), ("short", short)):
                    for f in range(F - 5, F):
                        X, Y = enc([x for x, _ in pr], [y for _, y in pr], f, L)
                        ms.setdefault(str(f), {})[f"{kind}{L}"] = float((net.fwd(X)[1].argmax(1) == Y).mean())
            extra["mm_struct"] = ms
        if c.get("dup_at") and not G:  # DUP: расхождение копий последнего удвоения и сжатие на одну копию (что она одна несёт из старого и нового)
            def oldnew():
                e = evaluate(net, tests); ml = mmlen()
                return {"old": float(np.mean([e[f]["acc"] for f in range(F - 5)])) if kid2.TASKS == "matmul" else float(np.mean([x["acc"] for x in e])),
                        "new47": {f: float(np.mean([ml[f][str(d)] for d in (4, 5, 6, 7)])) for f in ml} if kid2.TASKS == "matmul" else {}}
            dd = {"days": dups, "H": kid2.H}
            if dups:
                H2 = kid2.H // 2; dd["full"] = oldnew(); raw = net.p
                if c["dup_split"] == "fresh":  # что несут старые нейроны без новых
                    net.p = dup.old_only(raw); kid2.H = H2; dd["old_only"] = oldnew(); kid2.H = 2 * H2
                else:  # копии последнего удвоения: расхождение входов и состояний, плоский канал, сжатие на копию A и на B
                    Xp, _ = batch(np.random.default_rng(4549), list(range(F)) * 20, nd=7); hT = net.fwd(Xp)[0][1]
                    dd["wdiv"] = dup.wdiv(raw); dd["sdiv"] = float(np.abs(hT[:, :H2] - hT[:, H2:]).mean() / (np.abs(hT).mean() + 1e-12)); dd["canc"] = dup.canc(raw)
                    for nm, h in (("A", 0), ("B", 1)):
                        net.p = dup.collapse(raw, h); kid2.H = H2; dd[nm] = oldnew(); kid2.H = 2 * H2
                net.p = raw
            extra["dup"] = dd
        if G:  # GENOME: события, пары, «экспрессия» пар, канал, сжатие на копию A / B по задачам, выключенные связи, связность генов
            def pertask():
                e = evaluate(net, tests); ml = mmlen()
                return {"old": [float(e[f]["acc"]) for f in range(F - 5)], "new47": {f: float(np.mean([ml[f][str(d)] for d in (4, 5, 6, 7)])) for f in ml}}
            gg = {"events": gev, "H": kid2.H, "pairs": len(pairs), "full": pertask()}
            if pairs:
                gg["expr_div"] = genome.expr_div(net.fwd(Xg)[0][1], pairs).tolist(); gg["canc"] = genome.canc_pairs(net.p, pairs); raw, Hn = net.p, kid2.H
                for nm in ("A", "B"):
                    net.p = genome.collapse_pairs(raw, pairs, nm); kid2.H = net.p["Wo"].shape[0]; gg[nm] = pertask()
                net.p, kid2.H = raw, Hn
                gg["pair_labels"] = [labels[a] for a, _ in pairs]  # какие гены-оригиналы сохранили копию
            if conn0 is not None: gg["conn0"] = conn0
            if masks is not None: gg["knocked"] = genome.knocked(masks)
            extra["genome"] = gg
        return {"ign": float(np.mean([1 - e["acc"] for e in ev])), "self": float(np.mean([e["self"] for e in ev])),
                      "ood": float(np.mean([e["ood"] for e in ev])), "ood10": float(np.mean(o10)), "ood10_per": o10, "ood13": float(np.mean(o13)), "ood13_per": o13,
                      "T": Tb, "self_T": max(0., selfT(Tb)), "per": [[round(e["acc"], 3), round(e["self"], 3), round(e["ood"], 3)] for e in ev], **extra}
    final = fin(); fin_extra = {}
    if c.get("ema"):  # считывание тенью и снимком с тем же средним лагом; сырые веса возвращаются на место
        raw = net.p; net.p = net.ema; fin_extra["final_ema"] = fin()
        net.p = lagq[0][1]; fin_extra["final_lag"] = fin(); fin_extra["lag_steps"] = int(net.t - lagq[0][0]); net.p = raw
    summ = {"cfg": {**FULL, **cfg}, "seed": seed, "days": days, "day_all_open": first_all,
            "unlock_days": [r["unlocked_day"] for r in log if "unlocked_day" in r],
            "final": final, **fin_extra}
    with open(os.path.join(out, f"log_s{seed}.jsonl"), "w") as fh:
        for r in log: fh.write(json.dumps(r) + "\n")
    json.dump(summ, open(os.path.join(out, f"summary_s{seed}.json"), "w"), ensure_ascii=False)
    return summ


def _one(job):  # один сид в отдельном процессе (LAB_PAR); числа те же, что при последовательном прогоне — сид задаёт все потоки случайных чисел
    name, s, days, out = job
    return s, life(CFG[name], s, days, out)["final"]


if __name__ == "__main__":
    name, s0, s1, days, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    os.makedirs(out, exist_ok=True); t0 = time.time()
    todo = [(name, s, days, out) for s in range(s0, s1 + 1) if not os.path.exists(os.path.join(out, f"summary_s{s}.json"))]
    par = int(os.environ.get("LAB_PAR", 1))  # 14.12: на раннере 4 ядра, сид — один поток; задание ставит OPENBLAS_NUM_THREADS=1
    def report(s, r):
        print(f"{name} сид {s}: незн {r['ign']:.3f} самообм {r['self']:.3f} 5-значные {r['ood']:.3f}  ({time.time() - t0:.0f} с)", flush=True)
    if par > 1:  # пул закрывается при выходе из with — результаты читаются внутри
        from multiprocessing import get_context
        with get_context("fork").Pool(par) as pool:
            for s, r in pool.imap_unordered(_one, todo): report(s, r)
    else:
        for job in todo: report(*_one(job))
