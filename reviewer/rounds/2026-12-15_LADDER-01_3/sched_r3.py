"""Проверяющий, LADDER-01 р3, вопрос 5: сколько времени раннера экономит каждое отсечение по порядку §6 п. 5.
Модель — пул из 4 процессов, очередь FIFO, как в kid/ladder.py (part_life, part_cause): задачи подаются в том же порядке и в те же
моменты (цепочки — после детства, L_int2 — после детства без тормозов). Длительность задачи — её «sec» из json пилота.
Модель сверяется с «sec» всего задания. Запуск: python3 sched_r3.py <корень>"""
import json, sys, heapq
import numpy as np
ROOT = sys.argv[1]; SEEDS = range(900, 910)
def load(s, p): return json.load(open(f"{ROOT}/gha_out/ladder_p{s}_{p}/{p}.json", encoding="utf-8"))


def simulate(stages, procs=4):
    """stages: список (условие, [(имя, длит.)]) — условие None (подать сразу) или имя задачи, после окончания которой подавать.
    Главный поток подаёт по порядку: ждёт условие, затем подаёт свою пачку. Возвращает время окончания последней задачи."""
    free = [0.] * procs; heapq.heapify(free); done = {}; queue_t = 0.
    for cond, tasks in stages:
        if cond is not None: queue_t = max(queue_t, done[cond])
        for name, dur in tasks:
            t0 = max(heapq.heappop(free), queue_t); done[name] = t0 + dur; heapq.heappush(free, t0 + dur)
    return max(done.values())


def life_stages(d, drop=()):
    refs = [(f"{r['arm']}|{r['area']}", r["sec"]) for r in d["refs"] if r["arm"] not in drop]
    ch = [("child", d["child"]["sec"])]
    chains = [(c["arm"], c["sec"]) for c in d["chains"] if c["arm"] not in drop] + [(n["arm"], n["sec"]) for n in d["noarea"] if n["arm"] not in drop]
    return [(None, ch + refs), ("child", chains)]


def cause_stages(d, drop=()):
    a = {x["arm"]: x["sec"] for x in d["arms"]}; r = {x["arm"]: x["sec"] for x in d["refs"]}
    st = [(None, [("child", d["child"]["sec"])] + ([("child_nb", d["child_nb"]["sec"])] if "child_nb" not in drop else [])
           + [(k, r[k]) for k in ("LR90", "LR90nb") if k not in drop])]
    st.append(("child", [(k, a[k]) for k in ("L_base_L1", "L_base_L2", "L_base_L3", "L_int1", "L_int3", "L_int3_dmg", "L_int3_up", "L_int4", "L_int4_rand", "L_int5") if k not in drop]))
    if "child_nb" not in drop: st.append(("child_nb", [("L_int2", a["L_int2"])]))
    return st


tot = {}
cuts = {"нет отсечений": (), "1. L_base_L1/L2": ("L_base_L1", "L_base_L2"), "2. +без области": ("L_base_L1", "L_base_L2", "g_sp_noarea", "base_noarea"),
        "3. +R90slow4": ("L_base_L1", "L_base_L2", "g_sp_noarea", "base_noarea", "R90slow4"),
        "4. +R90dmg": ("L_base_L1", "L_base_L2", "g_sp_noarea", "base_noarea", "R90slow4", "R90dmg"),
        "5. +тормоза всю жизнь": ("L_base_L1", "L_base_L2", "g_sp_noarea", "base_noarea", "R90slow4", "R90dmg", "child_nb", "L_int2", "LR90nb", "L_int1")}
print("модель против «sec» задания (мин):")
for s in SEEDS:
    A, Bb, C = load(s, "lifeA"), load(s, "lifeB"), load(s, "cause")
    ma, mb, mc = simulate(life_stages(A)), simulate(life_stages(Bb)), simulate(cause_stages(C))
    print(f" {s}: lifeA {ma / 60:.1f} / {A['sec'] / 60:.1f}; lifeB {mb / 60:.1f} / {Bb['sec'] / 60:.1f}; cause {mc / 60:.1f} / {C['sec'] / 60:.1f}")
    for name, drop in cuts.items():
        t = (simulate(life_stages(A, drop)) + simulate(life_stages(Bb, drop)) + simulate(cause_stages(C, drop))) / 60
        tot.setdefault(name, []).append(t)
    # бесплатная ли LR90alt в «причине»: копия LR90 подаётся вместе со ссылками
    st = cause_stages(C); st[0] = (None, st[0][1] + [("LR90alt", {x["arm"]: x["sec"] for x in C["refs"]}["LR90"])])
    tot.setdefault("+LR90alt в «причине»", []).append((simulate(life_stages(A)) + simulate(life_stages(Bb)) + simulate(st)) / 60)
base = np.mean(tot["нет отсечений"])
print("\nсреднее на сид по модели (мин) и сидов в крыше 120 ч:")
for k, v in tot.items(): print(f" {k}: {np.mean(v):.1f} мин ({np.mean(v) - base:+.1f}); сидов в 120 ч: {int(120 * 60 // np.mean(v))}")
