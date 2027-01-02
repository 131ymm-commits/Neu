"""Школа Ноя — жизнь малыша дальше kid6 (слова автора 16.12.2026: «а давай будем уже учить Ноя. Мне кажется мы поняли как нужно
это делать. Подготовительный период окончен. Это не значит что мы останавливаемся в учебе. Все результаты и выводы записываются
и анализируются. Каждый день ищим апгрейды»). План школы — docs/school/README.md.

Жизнь — как kid/kid2.py: его сеть, день, ночь, учитель, проверки и формулы (импорт kid2; run ниже — копия kid2.run, совпадение
бит в бит при NOAH_SUBJ=0 проверяет kid/test_noah.py). Две добавки:
- NOAH_SUBJ=n — к 29 задачам kid6 добавляются задачи первых n предметов (kid/subjects.py: коды 29–50 мира LADDER).
  Новые уроки открываются тем же правилом kid2 (освоение 0,9 или 15 дней), входы под новые коды дорастают нулями (kid2.grow).
- NOAH_GROWS="ступень:k,…" — на входе в ступень малыш и близнец дорастают +k свежих нейронов: как kid2.grow_brain
  (kid/dup.py, double(split="fresh")), но k любое; при k = H — бит в бит double (kid/test_noah.py). Функция сохраняется.
- NOAH_FINAL=subject (README §8.4, с дня 2) — на последней ступени (открыты все уроки текущего предмета) доля «нового» идёт
  на задачи текущего предмета по их ошибке на проверке учителя, а не одной последней задаче. Без него — бит в бит прежнее.
- Учитель в школе (SCHOOL р2 № 10): переход со ступени, стоявшей дольше срока 15 дней, награды рычагу не даёт. С SCHOOL р3 № 1 —
  и переход, записанный до этого правила (день 1 школы, ступень 28, 796 дней): при старте дня награда снимается, рычаг
  пересчитывается (retro_no_reward). Без NOAH_SUBJ не действует.
kid/kid2.py, kid/gru.py и kid/ladder.py не меняются: они в замке теста LADDER-01.
python3 kid/noah.py <дней> <out> <state> [бюджет_с]   (окружение — как у роста kid6: KID_CELL=gru KID_LEN=7 KID_ORDER=msb
KID_DREAMFRESH=1 KID_EMA=0.999 KID_TASKS=matmul KID_GROW=24)"""
import json, os, shutil, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import kid2, dup, subjects

K = kid2
SUBJ = int(os.environ.get("NOAH_SUBJ", 0))
GROWS = {int(s): int(k) for s, k in (x.split(":") for x in os.environ.get("NOAH_GROWS", "").split(",") if x)}
FINAL = os.environ.get("NOAH_FINAL", "")
assert FINAL in ("", "subject"), "NOAH_FINAL — пусто или subject"
assert not FINAL or SUBJ, "NOAH_FINAL — только в школе (NOAH_SUBJ ≥ 1)"
if SUBJ:
    assert K.TASKS == "matmul" and K.F == 29, "школа продолжает kid6: нужен KID_TASKS=matmul"
    K.FAM = K.FAM + subjects.tasks(SUBJ); K.F = len(K.FAM); K.IN = 20 + K.F
assert all(29 <= s < K.F and k > 0 for s, k in GROWS.items()), "рост — только на входе в предмет школы"
CUR = list(range(subjects.first_code(SUBJ), K.F)) if SUBJ else []  # коды текущего (последнего открытого) предмета


def new_task(rng, st, err):
    """Задача доли «нового» (README §8.4). При NOAH_FINAL=subject на последней ступени — задача текущего предмета с вероятностью,
    пропорциональной её ошибке err (проверка учителя, та же, что у повторения); иначе — сама ступень st, без вызова rng (бит в бит kid2)."""
    if FINAL and st == K.F - 1:
        c = np.array(CUR); w = err[c]; return int(rng.choice(c, p=w / w.sum()))
    return st


def _fresh_k(p, R, k, zero=False):
    """Как dup._fresh, но новых нейронов k (у dup — ровно H): входы R, к старым нейронам и в ответ — 0; zero=True — нули вместо R."""
    H = p["Wo"].shape[0]; q = {}
    for kk in dup.IN_K: q[kk] = np.concatenate([p[kk], np.zeros((p[kk].shape[0], k), np.float32) if zero else R[kk]], 1)
    for kk in dup.B_K: q[kk] = np.concatenate([p[kk], np.zeros(k, np.float32)])
    for kk in dup.U_K:  # строки — источники (старые, новые), столбцы — приёмники (старые, новые); новые → старые = 0
        new_cols = np.zeros((H + k, k), np.float32) if zero else R[kk]
        q[kk] = np.concatenate([np.concatenate([p[kk], np.zeros((k, H), np.float32)], 0), new_cols], 1)
    q["Wo"] = np.concatenate([p["Wo"], np.zeros((k, p["Wo"].shape[1]), np.float32)], 0); q["bo"] = p["bo"].copy()
    return {kk: q[kk].astype(np.float32) for kk in p}


def add_fresh(net, rng, k):
    """+k свежих нейронов на месте (обобщение dup.double(split="fresh")): входы N(0, IN^−½), рекуррентные входы новых — N(0, (H+k)^−½)
    от всех H + k источников, выходы 0; моменты Adam и важность EWC новых — 0, якорь EWC новых — их веса. Возвращает новое H."""
    H = net.p["Wo"].shape[0]; IN = net.p["Wz"].shape[0]
    R = {kk: rng.normal(0, IN ** -.5, (IN, k)).astype(np.float32) for kk in dup.IN_K}
    R.update({kk: rng.normal(0, (H + k) ** -.5, (H + k, k)).astype(np.float32) for kk in dup.U_K})
    net.p = _fresh_k(net.p, R, k); net.m = _fresh_k(net.m, None, k, True); net.v = _fresh_k(net.v, None, k, True)
    if net.fisher is not None: net.fisher = _fresh_k(net.fisher, None, k, True); net.anchor = _fresh_k(net.anchor, R, k)
    return H + k


def grow_more(nets, meta, k):
    """+k свежих нейронов малышу и близнецу на входе в ступень — как kid2.grow_brain (зонд 4547, max|ΔP|; тень растёт теми же
    нейронами), зёрна [день, ступень, 4558] у малыша и [день, ступень, 4559] у близнеца; потоки обучения не трогает."""
    Xp, _ = K.batch(np.random.default_rng(4547), list(range(K.F)) * 4, nd=7); out = {}
    for who, salt in (("kid", 4558), ("twin", 4559)):
        n = nets[who]; H0 = n.p["Wo"].shape[0]; K._setH(H0); P0 = n.fwd(Xp)[1]
        add_fresh(n, np.random.default_rng([meta["day"], meta["stage"], salt]), k); K._setH(H0 + k)
        if hasattr(n, "ema"): n.ema = _fresh_k(n.ema, {kk: n.p[kk][:, H0:] for kk in dup.IN_K + dup.U_K}, k)
        out[who] = {"H": int(n.p["Wo"].shape[0]), "maxdP": float(np.abs(n.fwd(Xp)[1] - P0).max())}
    K._setH(out["kid"]["H"]); meta["H"] = K.H
    meta.setdefault("grows", {})[str(meta["stage"])] = {"day": meta["day"], "k": k, **out}
    return out


def retro_no_reward(meta):
    """SCHOOL р3 № 1: правило № 10 (в школе ступень дольше срока рычагу награды не даёт) — и для переходов, записанных до него.
    Переход, открывший урок школы (ступень ≥ первый код − 1 = 28; до школы таких не было: у kid6 ступень 28 — последняя), с днями
    больше срока и без no_reward: n − 1, r − 1/дни, no_reward и пометка retro; рычаг — заново по UCB той же формулы, что при переходе.
    Переходы до школы (kid6, ступень 23 → 24, 4708 дней) не трогает. Повторный вызов ничего не меняет. Возвращает снятые записи."""
    T = meta["teacher"]; fixed = []
    for h in T["hist"]:
        if h["stage"] + 1 >= subjects.first_code(1) and h["days"] > K.MAXSTAGE and not h.get("no_reward"):
            j = T["arms"].index(h["arm"]); T["n"][j] -= 1; T["r"][j] -= 1 / h["days"]
            h["no_reward"] = True; h["retro"] = "SCHOOL р3 № 1"; fixed.append(dict(h))
    if fixed:
        cur0 = T["cur"]; tot = sum(T["n"])
        ucb = [(T["r"][j] / T["n"][j] + .3 * np.sqrt(np.log(tot + 1) / T["n"][j])) if T["n"][j] else 9 for j in range(len(T["arms"]))]
        T["cur"] = int(np.argmax(ucb))
        T.setdefault("retro", []).append({"day": meta["day"], "fixed": fixed, "cur_before": cur0, "cur_after": T["cur"], "ucb": [float(u) for u in ucb]})
        print(f"учитель (SCHOOL р3 № 1): сняты награды переходов дольше срока — {[(h['stage'], h['days']) for h in fixed]};"
              f" рычаг {T['arms'][cur0]} → {T['arms'][T['cur']]}", flush=True)
    return fixed


def run(days, out, state, budget):
    """Копия kid2.run (модульные имена — через K); добавки — только строки с NOAH (subj и рост grow_more)."""
    Net = K._net()
    os.makedirs(out, exist_ok=True); os.makedirs(state, exist_ok=True); tests = K.make_tests()
    if os.path.exists(os.path.join(state, "state.npz")): nets, meta = K.load(state)
    else:
        nets = {"kid": K.shadow(K.orient(Net(np.random.default_rng(1)))), "twin": K.orient(Net(np.random.default_rng(1)))}
        meta = {"world": 2, "day": 0, "stage": 0, "sd": 0, "mood": 0., "best": {"kid": [0] * K.F, "twin": [0] * K.F}}
        if (K.ORDER, K.DREAMFRESH, K.EMA) != ("lsb", 0, 0.): meta.update(order=K.ORDER, dreamfresh=K.DREAMFRESH, ema=K.EMA)
    assert meta.get("subj", 0) <= SUBJ, "состояние уже училось большему числу предметов"  # NOAH
    if SUBJ: meta["subj"] = SUBJ  # NOAH
    meta.setdefault("teacher", {"arms": K.TEACH, "n": [0] * len(K.TEACH), "r": [0.] * len(K.TEACH), "cur": 1, "hist": []})
    if SUBJ: retro_no_reward(meta)  # NOAH: SCHOOL р3 № 1 — награда перехода дня 1 (796 дней) снимается задним числом
    mem, prio = [], []; t0 = time.time(); logp = os.path.join(state, "log.jsonl"); d0 = meta["day"]
    for _ in range(days):
        if time.time() - t0 > budget: print("стоп по времени", flush=True); break
        rng = np.random.default_rng(1000 + meta["day"]); meta["day"] += 1; st = meta["stage"]; kid, twin = nets["kid"], nets["twin"]
        cur = K.evaluate(kid, tests); err = np.array([1 - cur[f]["acc"] + cur[f]["self"] + .02 for f in range(st + 1)])
        dop = pain = 0.
        for i in range(0, K.DAY, K.B):
            pnew = meta["teacher"]["arms"][meta["teacher"]["cur"]]
            fk = [new_task(rng, st, err) if rng.random() < pnew else int(rng.choice(st + 1, p=err / err.sum())) for _ in range(K.B)]  # NOAH
            X, Y = K.batch(rng, fk); _, P = kid.fwd(X); cf = P.max(1); ok = (P.argmax(1) == Y).astype(np.float32)
            rpe = ok - cf; pn = (1 - ok) * cf; dop = .95 * dop + .05 * rpe.mean(); pain = .95 * pain + .05 * pn.mean()
            meta["mood"] = .995 * meta["mood"] + .005 * float(rpe.mean())
            kid.step(X, Y, (1 + 2 * pn).astype(np.float32), 1e-3 * (1 - .5 * i / K.DAY) * (1.2 if meta["mood"] > 0 else 1), ewc=20.)
            mem.append((list(fk), X.shape[0]) if K.DREAMFRESH else (X, Y)); prio.append(float(.05 + 2 * np.maximum(rpe, 0).mean() + .5 * pn.mean()))
            ft = [st if rng.random() < .6 else int(rng.integers(0, st + 1)) for _ in range(K.B)]
            Xt, Yt = K.batch(rng, ft); twin.step(Xt, Yt, np.ones(K.B, np.float32), 1e-3)
        if len(mem) > K.MEMN // K.B:
            keep = sorted(np.argsort(-np.array(prio) * rng.random(len(prio)))[:K.MEMN // K.B]); mem = [mem[i] for i in keep]; prio = [prio[i] for i in keep]
        pr = np.array(prio); pr /= pr.sum()
        for i in range(0, K.NIGHT, K.B):
            j = int(rng.choice(len(mem), p=pr)); X, Y = mem[j]
            if K.DREAMFRESH: X, Y = K.batch(rng, X, nd=Y)  # та же задача и длина, новые числа (как dreamfresh в kid/lab.py)
            kid.step(X, Y, np.ones(len(Y), np.float32), 5e-4, ewc=20.)
            Xt, Yt = K.batch(rng, [st] * K.B); twin.step(Xt, Yt, np.ones(K.B, np.float32), 1e-3)
        kid.consolidate([K.batch(rng, m[0], nd=m[1]) for m in mem] if K.DREAMFRESH else mem, rng)
        rec = {"day": meta["day"], "stage": st, "stage_name": K.FAM[st][0], "dopamine": round(float(dop), 4), "pain": round(float(pain), 4), "mood": round(meta["mood"], 4)}
        for who in ("kid", "twin"):
            ev = K.evaluate(nets[who], tests); seen = range(st + 1)
            for f in seen: meta["best"][who][f] = max(meta["best"][who][f], ev[f]["acc"])
            rec[who] = {"per": ev, "ignorance": float(np.mean([1 - ev[f]["acc"] for f in seen])), "self_deception": float(np.mean([ev[f]["self"] for f in seen])),
                        "ood": float(np.mean([ev[f]["ood"] for f in seen])), "forgetting": float(np.mean([meta["best"][who][f] - ev[f]["acc"] for f in seen]))}
        if K.EMA and (meta["day"] % 10 == 0 or meta["day"] == d0 + days):  # тень — проверка раз в 10 дней (считывание, не обучение)
            sh = K.orient(Net(np.random.default_rng(0))); sh.p = kid.ema; ev = K.evaluate(sh, tests); seen = range(st + 1)
            rec["kid_ema"] = {"ignorance": float(np.mean([1 - ev[f]["acc"] for f in seen])), "self_deception": float(np.mean([ev[f]["self"] for f in seen])),
                              "ood": float(np.mean([ev[f]["ood"] for f in seen]))}
        meta["sd"] += 1
        if st < K.F - 1 and (rec["kid"]["per"][st]["acc"] >= K.MASTER or meta["sd"] >= K.MAXSTAGE):
            T = meta["teacher"]; i = T["cur"]; paid = not SUBJ or meta["sd"] <= K.MAXSTAGE  # NOAH: SCHOOL р2 № 10 — в школе ступень дольше срока
            if paid: T["n"][i] += 1; T["r"][i] += 1 / meta["sd"]  # NOAH: была последней до нового предмета; её длину задаёт школа, а не рычаг — без награды (без NOAH_SUBJ — как kid2)
            T["hist"].append({"stage": st, "arm": T["arms"][i], "days": meta["sd"], **({} if paid else {"no_reward": True})})  # NOAH
            tot = sum(T["n"]); ucb = [(T["r"][j] / T["n"][j] + .3 * np.sqrt(np.log(tot + 1) / T["n"][j])) if T["n"][j] else 9 for j in range(len(T["arms"]))]
            T["cur"] = int(np.argmax(ucb)); rec["teacher"] = {"arm_used": T["arms"][i], "days": meta["sd"], "next_arm": T["arms"][T["cur"]]}
            meta["stage"] += 1; meta["sd"] = 0; rec["unlocked"] = K.FAM[meta["stage"]][0]
            if meta["stage"] == K.GROW and "grown" not in meta: rec["grow"] = K.grow_brain(nets, meta)
            if meta["stage"] in GROWS and str(meta["stage"]) not in meta.get("grows", {}): rec["grow_more"] = grow_more(nets, meta, GROWS[meta["stage"]])  # NOAH
        open(logp, "a").write(json.dumps(rec, ensure_ascii=False) + "\n")
        k, t = rec["kid"], rec["twin"]
        print(f"день {rec['day']:4d} «{rec['stage_name']}»: малыш незн {k['ignorance']:.3f} самообм {k['self_deception']:.3f} вне {k['ood']:.3f} забыв {k['forgetting']:.3f}"
              f" | близнец незн {t['ignorance']:.3f} самообм {t['self_deception']:.3f} вне {t['ood']:.3f} забыв {t['forgetting']:.3f}", flush=True)
        if meta["day"] % 20 == 0: K.save(state, nets, meta, mem)
    K.save(state, nets, meta, mem); shutil.copy(logp, os.path.join(out, "log.jsonl"))


if __name__ == "__main__":
    run(int(sys.argv[1]), sys.argv[2], sys.argv[3], float(sys.argv[4]) if len(sys.argv) > 4 else 300 * 60)
