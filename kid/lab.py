"""Лаборатория Ной-малыша: один малыш с заданным набором механизмов, мир 2 (kid2: цифры, рекуррентная сеть, 16 задач).
Разведка, не опыт с вердиктом: выбирает, что ставить в PREREG (правило CLAUDE.md: пилот не меньше 10 сидов).
python3 kid/lab.py <ветвь> <сид_от> <сид_до> <дней> <out>
Ветви — словарь CFG ниже; каждая отличается от full одним механизмом (кроме none — всё выключено)."""
import json, os, sys, time
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
import kid2
from kid2 import F, FAM, RNN, batch, make_tests, evaluate

FULL = dict(curio=1, pain=1, mood=1, decay=1, sleep=1, dream="good", ewc=20., H=128, lr=1e-3)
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
}
DAY = int(os.environ.get("LAB_DAY", 10000)); B = 32; MEMN = 20000


def life(cfg, seed, days, out):
    c = {**FULL, **cfg}; kid2.H = c["H"]
    rng0 = np.random.default_rng(seed); net = RNN(rng0); tests = make_tests()
    stage = sd = 0; mood = 0.; best = [0.] * F; mem, prio = [], []; log = []; first_all = None
    for day in range(1, days + 1):
        rng = np.random.default_rng(seed * 100000 + day)
        cur = evaluate(net, tests); err = np.array([1 - cur[f]["acc"] + cur[f]["self"] + .02 for f in range(stage + 1)])
        for i in range(0, DAY, B):
            if c["curio"]: fk = [stage if rng.random() < .6 else int(rng.choice(stage + 1, p=err / err.sum())) for _ in range(B)]
            else: fk = [stage if rng.random() < .6 else int(rng.integers(0, stage + 1)) for _ in range(B)]
            X, Y = batch(rng, fk); _, P = net.fwd(X); cf = P.max(1); ok = (P.argmax(1) == Y).astype(np.float32)
            rpe = ok - cf; pn = (1 - ok) * cf; mood = .995 * mood + .005 * float(rpe.mean())
            lr = c["lr"] * ((1 - .5 * i / DAY) if c["decay"] else 1) * (1.2 if c["mood"] and mood > 0 else 1)
            w = (1 + 2 * pn).astype(np.float32) if c["pain"] else np.ones(B, np.float32)
            net.step(X, Y, w, lr, ewc=c["ewc"])
            if c["sleep"]:
                mem.append((X, Y))
                prio.append({"good": .05 + 2 * np.maximum(rpe, 0).mean() + .5 * pn.mean(),
                             "bad": .05 + pn.mean() + np.abs(rpe).mean(), "uniform": 1.}[c["dream"]])
        if c["sleep"]:
            if len(mem) > MEMN // B:
                keep = sorted(np.argsort(-np.array(prio) * rng.random(len(prio)))[:MEMN // B]); mem = [mem[i] for i in keep]; prio = [prio[i] for i in keep]
            pr = np.array(prio, float); pr /= pr.sum()
            for i in range(0, DAY, B):
                X, Y = mem[int(rng.choice(len(mem), p=pr))]; net.step(X, Y, np.ones(len(Y), np.float32), c["lr"] * (.5 if c["decay"] else 1), ewc=c["ewc"])
        else:
            for i in range(0, DAY, B):
                X, Y = batch(rng, [stage] * B); net.step(X, Y, np.ones(B, np.float32), c["lr"] * (.5 if c["decay"] else 1), ewc=c["ewc"])
        if c["ewc"] and mem: net.consolidate(mem, rng)
        elif c["ewc"]:
            fake = [batch(rng, [int(rng.integers(0, stage + 1)) for _ in range(B)]) for _ in range(40)]; net.consolidate(fake, rng)
        ev = evaluate(net, tests); seen = range(stage + 1)
        for f in seen: best[f] = max(best[f], ev[f]["acc"])
        rec = {"day": day, "stage": stage, "ign": float(np.mean([1 - ev[f]["acc"] for f in seen])), "self": float(np.mean([ev[f]["self"] for f in seen])),
               "ood": float(np.mean([ev[f]["ood"] for f in seen])), "forget": float(np.mean([best[f] - ev[f]["acc"] for f in seen]))}
        if day % 25 == 0 or day == days: rec["per"] = [[round(e["acc"], 3), round(e["self"], 3), round(e["ood"], 3)] for e in ev]
        log.append(rec); sd += 1
        if stage < F - 1 and (ev[stage]["acc"] >= .9 or sd >= 15): stage += 1; sd = 0
        elif stage == F - 1 and first_all is None: first_all = day
    ev = evaluate(net, tests)
    summ = {"cfg": {**FULL, **cfg}, "seed": seed, "days": days, "day_all_open": first_all,
            "final": {"ign": float(np.mean([1 - e["acc"] for e in ev])), "self": float(np.mean([e["self"] for e in ev])),
                      "ood": float(np.mean([e["ood"] for e in ev])), "per": [[round(e["acc"], 3), round(e["self"], 3), round(e["ood"], 3)] for e in ev]}}
    with open(os.path.join(out, f"log_s{seed}.jsonl"), "w") as fh:
        for r in log: fh.write(json.dumps(r) + "\n")
    json.dump(summ, open(os.path.join(out, f"summary_s{seed}.json"), "w"), ensure_ascii=False)
    return summ


if __name__ == "__main__":
    name, s0, s1, days, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    os.makedirs(out, exist_ok=True); t0 = time.time()
    for s in range(s0, s1 + 1):
        if os.path.exists(os.path.join(out, f"summary_s{s}.json")): continue
        r = life(CFG[name], s, days, out)["final"]
        print(f"{name} сид {s}: незн {r['ign']:.3f} самообм {r['self']:.3f} 5-значные {r['ood']:.3f}  ({time.time() - t0:.0f} с)", flush=True)
