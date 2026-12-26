#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: сухой прогон цепочки и проверки до регистрации. У каждой проверки записано, чем она может провалиться.

Запуск: python3 checks_orbit.py <папка вывода> [--require-gym]
  1. правда: динамика маятника сверена со второй реализацией (gymnasium Pendulum-v1), шаг в шаг;
  2. правда: положительные и отрицательные контроли критерия «решено» (ручной регулятор против заведомо плохих);
  3. знак шага поиска у каждого правила на подставной награде с известным градиентом;
  4. преобразования не меняют функцию сети; заведомо неверное преобразование — меняет;
  5. ковариантные правила: траектория в точке lam равна преобразованной траектории в точке 1 бит в бит;
  6. мутанты: изотропное правило, diag с общей начальной sig и smg с абсолютным полом тождество нарушают;
  7. детерминизм: повтор и счёт в несколько процессов дают тот же вывод;
  8. исполнитель: продолжение с места, пустая часть, ошибка прогона (код выхода, поле error), расходимость весов
     (мгновенная и постепенная: веса конечны, а квадраты норм переполнены);
  9. план детерминирован.
Код выхода 1, если не прошла хоть одна проверка. Это проверка кода на малых размерах, а не пилот: чисел о задаче не даёт.
"""
import hashlib
import json
import math
import os
import subprocess
import sys
import time

import numpy as np

import orbit_core as oc

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
checks = {}
fail_modes = {}
info = {}


def chk(name, ok, can_fail):
    checks[name] = bool(ok)
    fail_modes[name] = can_fail


def sha_file(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


# --- регуляторы для контролей правды (не сети): obs -> момент

def ctrl_good(th, thd):
    """Раскачка по энергии и удержание у верха. В координатах среды theta = 0 — верх."""
    a = oc.angle_normalize(th)
    energy = 0.5 * thd ** 2 + 1.5 * oc.G_ACC / oc.LENGTH * (np.cos(a) - 1.0)  # ноль — покой наверху
    swing = np.where(energy < 0, np.sign(thd + 1e-12), -np.sign(thd + 1e-12)) * oc.MAX_TORQUE
    hold = -(12.0 * a + 3.0 * thd)
    near = (np.abs(a) < 0.6) & (np.abs(thd) < 3.0)
    return np.where(near, hold, swing)


def rollout_ctrl(ctrl, th0, thd0, steps=oc.EPISODE_STEPS):
    th, thd = th0.copy(), thd0.copy()
    total = np.zeros_like(th)
    for _ in range(steps):
        th, thd, cost = oc.env_step(th, thd, ctrl(th, thd))
        total -= cost
    return total


def base_cfg(**kw):
    c = {"arm": "iso", "act": "relu", "transform": "none", "lam": 1.0, "sigma": 0.05, "alpha": 3e-5, "omega": 0.1,
         "pairs": 8, "episodes": 2, "generations": 30, "eval_every": 10}
    c.update(kw)
    return c


def traj(seed, lam, **kw):
    cfg = base_cfg(transform="scale" if lam != 1.0 else "none", lam=lam, **kw)
    r = oc.run(cfg, seed)
    return r["rec"]["eval"], r["rec"]["train"], oc.theta_sha(oc.t_scale(r["theta"], 1.0 / lam)), r


def main():
    out_dir = sys.argv[1]
    require_gym = "--require-gym" in sys.argv
    os.makedirs(out_dir, exist_ok=True)
    t_start = time.time()
    th_e, thd_e = oc.eval_states()

    # --- 1. динамика против gymnasium
    gym_status = "нет пакета"
    try:
        import gymnasium as gym
        env = gym.make("Pendulum-v1").unwrapped
        rng = np.random.default_rng(11)
        worst_r, worst_s = 0.0, 0.0
        for ep in range(8):
            env.reset(seed=ep)
            th, thd = float(rng.uniform(-np.pi, np.pi)), float(rng.uniform(-1, 1))
            env.state = np.array([th, thd])
            a_th, a_thd = np.array([th]), np.array([thd])
            for _ in range(oc.EPISODE_STEPS):
                u = float(rng.uniform(-3.0, 3.0))  # шире предела момента: проверяется и обрезка
                _, rew, _, _, _ = env.step(np.array([u], dtype=np.float64))
                a_th, a_thd, cost = oc.env_step(a_th, a_thd, np.array([u]))
                worst_r = max(worst_r, abs(float(rew) + float(cost[0])))
                worst_s = max(worst_s, abs(float(env.state[0]) - float(a_th[0])), abs(float(env.state[1]) - float(a_thd[0])))
        e0 = gym.make("Pendulum-v1").unwrapped
        spec_ok = (e0.max_speed == oc.MAX_SPEED and e0.max_torque == oc.MAX_TORQUE and e0.dt == oc.DT and e0.g == oc.G_ACC
                   and e0.m == oc.MASS and e0.l == oc.LENGTH)
        gym_status = "gymnasium %s" % gym.__version__
        info["gym"] = {"version": gym.__version__, "max_abs_reward_diff": worst_r, "max_abs_state_diff": worst_s,
                       "constants_equal": bool(spec_ok), "episodes": 8, "steps": oc.EPISODE_STEPS}
        chk("1: динамика и награда совпадают с gymnasium Pendulum-v1 шаг в шаг (1e-9) и константы среды те же",
            worst_r < 1e-9 and worst_s < 1e-9 and spec_ok,
            "если порядок обрезки скорости, формула награды или константы у меня другие, расхождение накопится за шаги")
    except ImportError:
        chk("1: динамика и награда совпадают с gymnasium Pendulum-v1 шаг в шаг (1e-9) и константы среды те же",
            not require_gym, "нет пакета gymnasium: сверка не шла (на раннере пакет обязателен)")
    info["gym_status"] = gym_status

    # --- 2. контроли правды
    good = float(rollout_ctrl(ctrl_good, th_e, thd_e).mean())
    rng = np.random.default_rng(12)
    bad = {"нулевой момент": float(rollout_ctrl(lambda a, b: np.zeros_like(a), th_e, thd_e).mean()),
           "наибольший момент в одну сторону": float(rollout_ctrl(lambda a, b: np.full_like(a, oc.MAX_TORQUE), th_e, thd_e).mean()),
           "случайный момент": float(rollout_ctrl(lambda a, b: rng.uniform(-2, 2, a.shape), th_e, thd_e).mean()),
           "хороший регулятор с обратным знаком": float(rollout_ctrl(lambda a, b: -ctrl_good(a, b), th_e, thd_e).mean())}
    nets = []
    for s in range(20):
        nets.append(oc.eval_return(oc.init_theta(np.random.default_rng(1000 + s)), "relu"))
    info["truth_controls"] = {"good_controller": good, "bad_controllers": bad,
                              "random_nets_min_median_max": [float(np.min(nets)), float(np.median(nets)), float(np.max(nets))]}
    chk("2: ручной регулятор (раскачка и удержание) набирает больше −300, каждый заведомо плохой и 20 случайных сетей — "
        "меньше −700",
        good > -300 and all(v < -700 for v in bad.values()) and max(nets) < -700,
        "если награда среды не различает подъём с удержанием и вращение или висение, зазора между ними не будет; "
        "порог «решено» выбирается внутри этого зазора")

    # --- 3. знак шага на подставной награде
    rows3 = {}
    for arm, sg in (("iso", 0.05), ("diag", 0.05), ("smg", 0.01), ("mult", 0.2), ("norm", 0.2)):
        cos = []
        for seed in range(9000, 9060):
            th0 = oc.make_theta0(seed, "relu", "none", 1.0)
            target = th0 + np.random.default_rng(seed).normal(0, 0.3, oc.P_TOTAL)
            r = oc.run(base_cfg(arm=arm, sigma=sg, alpha=1e-9, generations=1, eval_every=1), seed,
                       fitness_stub=lambda pop, t=target: -np.sum((pop - t[None, :]) ** 2, axis=1))
            step = r["theta"] - th0
            grad = -2.0 * (th0 - target)
            cos.append(float(step @ grad / (np.linalg.norm(step) * np.linalg.norm(grad))))
        m, se = float(np.mean(cos)), float(np.std(cos, ddof=1) / math.sqrt(len(cos)))
        rows3[arm] = {"mean_cos": m, "se": se, "z": m / se}
    info["step_sign"] = rows3
    chk("3: у каждого правила шаг в среднем направлен по градиенту подставной награды (z > 5 на 60 сидах)",
        all(v["z"] > 5 for v in rows3.values()),
        "если знак шага или разность зеркальных пар перепутаны, косинус был бы отрицательным")

    # --- 4. преобразования и функция сети
    worst_scale, worst_rho, worst_perm, worst_flip, wrong = 0.0, 0.0, 0.0, 0.0, []
    for seed in range(9000, 9005):
        t1 = oc.make_theta0(seed, "relu", "none", 1.0)
        e1, rho1 = oc.eval_return(t1, "relu"), oc.balance(t1)[0]
        for lam in (0.25, 0.5, 2.0, 4.0):
            tl = oc.make_theta0(seed, "relu", "scale", lam)
            worst_scale = max(worst_scale, abs(oc.eval_return(tl, "relu") - e1))
            worst_rho = max(worst_rho, abs(oc.balance(tl)[0] - rho1 - math.log(lam)))
        worst_perm = max(worst_perm, abs(oc.eval_return(oc.make_theta0(seed, "relu", "perm", 1.0), "relu") - e1) / abs(e1))
        tt = oc.make_theta0(seed, "tanh", "none", 1.0)
        et = oc.eval_return(tt, "tanh")
        worst_flip = max(worst_flip, abs(oc.eval_return(oc.make_theta0(seed, "tanh", "flip", 1.0), "tanh") - et) / abs(et))
        p = {k: v.copy() for k, v in oc.split(t1).items()}
        p["W1"] *= 4.0
        p["b1"] *= 4.0
        p["W2"] *= 4.0  # заведомо неверно: оба слоя умножены
        wrong.append(abs(oc.eval_return(oc.join(p), "relu") - e1))
    info["transforms"] = {"scale_max_abs_eval_diff": worst_scale, "scale_max_abs_rho_error": worst_rho,
                          "perm_max_rel_eval_diff": worst_perm, "flip_max_rel_eval_diff": worst_flip,
                          "wrong_transform_min_abs_eval_diff": float(min(wrong))}
    chk("4: scale при lam = 1/4, 1/2, 2, 4 не меняет награду на закрытом наборе ни на бит, rho сдвигается на ln lam "
        "(1e-12); perm и flip не меняют награду (1e-9)",
        worst_scale == 0.0 and worst_rho < 1e-12 and worst_perm < 1e-9 and worst_flip < 1e-9,
        "если преобразование задевает не те слои или пороги, функция сети изменится")
    chk("4м: заведомо неверное преобразование (оба слоя умножены на 4) награду меняет на каждом из 5 сидов",
        min(wrong) > 1e-3, "если бы сравнение наград не видело изменения функции, проверка 4 ничего бы не значила")

    # --- 5 и 6. точные тождества и мутанты
    exact, mutants = {}, {}
    cases = [("smg", {"sigma": 0.01, "alpha": 1e-5}), ("mult", {"sigma": 0.2, "alpha": 1e-3}),
             ("norm", {"sigma": 0.2, "alpha": 1e-3}), ("diag_cov", {"arm": "diag"})]
    for name, kw in cases:
        ok, n = True, 0
        for seed in (9000, 9001, 9002):
            a = dict(kw)
            arm = a.pop("arm", name)
            e1, tr1, h1, _ = traj(seed, 1.0, arm=arm, **a)
            for lam in (0.25, 4.0):
                extra = dict(a, sig_init="cov") if name == "diag_cov" else a
                el, trl, hl, _ = traj(seed, lam, arm=arm, **extra)
                ok = ok and el == e1 and trl == tr1 and hl == h1
                n += 1
        exact[name] = {"pairs_checked": n, "all_identical": bool(ok)}
    mcases = [("iso", {"arm": "iso"}, {}), ("diag_scalar", {"arm": "diag"}, {}),
              ("smg_floor", {"arm": "smg", "sigma": 0.01, "alpha": 1e-5, "smg_floor": 0.05}, {})]
    for name, kw, _ in mcases:
        differ, n = 0, 0
        for seed in (9000, 9001, 9002):
            e1, tr1, h1, _ = traj(seed, 1.0, **kw)
            for lam in (0.25, 4.0):
                el, trl, hl, _ = traj(seed, lam, **kw)
                differ += int(hl != h1 and el != e1)
                n += 1
        mutants[name] = {"pairs_checked": n, "pairs_differ": differ}
    lam3 = []
    for name, kw in cases[:3]:
        e1, _, h1, _ = traj(9000, 1.0, arm=name, **kw)
        el, _, hl, _ = traj(9000, 3.0, arm=name, **kw)
        lam3.append({"arm": name, "hash_equal": hl == h1, "first_eval_abs_diff": abs(el[0] - e1[0]),
                     "last_eval_abs_diff": abs(el[-1] - e1[-1])})
    info["exact"] = exact
    info["mutants"] = mutants
    info["lam_3_not_power_of_two"] = lam3
    chk("5: правила smg, mult, norm и diag с преобразованной sig: награды по ходу и итоговые веса в точках lam = 1/4 и 4 "
        "те же бит в бит, что в точке 1 (3 сида, 30 поколений)",
        all(v["all_identical"] for v in exact.values()),
        "если в правиле есть величина, не ковариантная к масштабу (абсолютный порог, общая медиана по разным слоям, "
        "шаг из сырых случайных чисел), траектории разойдутся")
    chk("6: мутанты тождество нарушают: изотропное правило, diag с общей начальной sig и smg с абсолютным полом "
        "чувствительности дают другие веса и награды в каждой из 6 пар",
        all(v["pairs_differ"] == v["pairs_checked"] for v in mutants.values()),
        "если сравнение траекторий совпадает у любых правил (например, сравнивается не то), проверка 5 пуста")

    # --- 7–9. исполнитель, детерминизм, план
    cfg_dry = {"stage": "dry", "common": {"pairs": 4, "episodes": 2, "generations": 6, "eval_every": 3, "omega": 0.1},
               "seeds": [9000, 2],
               "conditions": [
                   {"cond": "iso_l1", "arm": "iso", "act": "relu", "transform": "none", "lam": 1.0,
                    "grid": {"sigma": [0.05], "alpha": [1e-5, 3e-5]}},
                   {"cond": "iso_l4", "arm": "iso", "act": "relu", "transform": "scale", "lam": 4.0,
                    "hp": [{"tag": "x", "sigma": 0.05, "alpha": 3e-5}]},
                   {"cond": "diag_l4", "arm": "diag", "act": "relu", "transform": "scale", "lam": 4.0,
                    "hp": [{"tag": "x", "sigma": 0.05, "alpha": 3e-5}]},
                   {"cond": "smg_l1", "arm": "smg", "act": "relu", "transform": "none", "lam": 1.0,
                    "hp": [{"tag": "x", "sigma": 0.01, "alpha": 1e-5}]},
                   {"cond": "tanh_flip", "arm": "iso", "act": "tanh", "transform": "flip", "lam": 1.0,
                    "hp": [{"tag": "x", "sigma": 0.05, "alpha": 3e-5}]},
                   {"cond": "relu_perm", "arm": "iso", "act": "relu", "transform": "perm", "lam": 1.0,
                    "hp": [{"tag": "x", "sigma": 0.05, "alpha": 3e-5}]},
                   {"cond": "boom", "arm": "iso", "act": "relu", "transform": "none", "lam": 1.0,
                    "hp": [{"tag": "x", "sigma": 0.05, "alpha": 1e300}]}]}
    cpath = os.path.join(out_dir, "config_dry.json")
    json.dump(cfg_dry, open(cpath, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    py = sys.executable

    def call(*a):
        return subprocess.run([py] + list(a), cwd=HERE, capture_output=True, text=True)

    p1, p2 = os.path.join(out_dir, "plan_dry.json"), os.path.join(out_dir, "plan_dry_again.json")
    c1 = call("make_plan.py", cpath, p1)
    c2 = call("make_plan.py", cpath, p2)
    plan = json.load(open(p1, encoding="utf-8"))
    chk("9: план детерминирован (два построения — один sha256) и содержит 16 прогонов 7 условий",
        c1.returncode == 0 and c2.returncode == 0 and sha_file(p1) == sha_file(p2) and len(plan["runs"]) == 16
        and len({r["cond"] for r in plan["runs"]}) == 7,
        "если порядок прогонов зависит от порядка обхода словаря или времени, хеш плана в регистрации ничего не закрепит")
    os.remove(p2)

    d1, d2 = os.path.join(out_dir, "dry_w1"), os.path.join(out_dir, "dry_w2")
    r1 = [call("run_orbit.py", p1, d1, "--part", "%d/2" % i, "--workers", "1") for i in range(2)]
    r2 = [call("run_orbit.py", p1, d2, "--part", "%d/2" % i, "--workers", "2") for i in range(2)]

    def load(d, i, k=2):
        return json.load(open(os.path.join(d, "runs_part%dof%d.json" % (i, k)), encoding="utf-8"))

    def strip(o):
        o = dict(o)
        for key in ("seconds", "workers"):
            o.pop(key, None)
        o["runs"] = [{kk: vv for kk, vv in r.items() if kk != "seconds"} for r in o["runs"]]
        return o

    f1, f2 = [load(d1, i) for i in range(2)], [load(d2, i) for i in range(2)]
    ids = sorted(r["id"] for f in f1 for r in f["runs"])
    chk("7: счёт в один и в два процесса даёт одинаковый вывод; части покрывают план без пропусков и повторов",
        all(strip(a) == strip(b) for a, b in zip(f1, f2)) and ids == sorted(r["id"] for r in plan["runs"])
        and all(c.returncode == 0 for c in r1 + r2),
        "если результат зависит от порядка счёта или прогон попадает в две части, вывод частей разойдётся")
    boom = [r for f in f1 for r in f["runs"] if r["cond"] == "boom"]
    chk("8а: расходимость весов не роняет часть: у прогонов с шагом 1e300 записано diverged_at, поле error пусто",
        len(boom) == 2 and all(r["diverged_at"] is not None for r in boom) and all(f["error"] is None for f in f1)
        and all(r["diverged_at"] is None for f in f1 for r in f["runs"] if r["cond"] != "boom"),
        "если расходимость даёт исключение или не записывается, часть упадёт или прогон будет засчитан как обычный")
    # 7с. все прогоны одного сида лежат в одной части и тогда, когда у условий разное число сидов (как в пилоте Б и тесте)
    import run_orbit as ro
    plan_u = [{"id": "%s|%d" % (c, sd), "cond": c, "seed": sd}
              for c, cnt in (("a", 8), ("b", 3), ("c", 8)) for sd in range(9100, 9100 + cnt)]
    by_seed, by_row = {}, {}
    for j, it in enumerate(plan_u):
        by_seed.setdefault(it["seed"], set()).add(ro.part_of(it, 4))
        by_row.setdefault(it["seed"], set()).add(j % 4)  # мутант: первая редакция делила план по номеру строки
    real_parts = {}
    for i in range(2):
        for r in json.load(open(os.path.join(d1, "runs_part%dof2.json" % i), encoding="utf-8"))["runs"]:
            real_parts.setdefault(r["seed"], set()).add(i)
    info["parts_by_seed"] = {"stub_split_seeds": sum(1 for v in by_seed.values() if len(v) > 1),
                             "mutant_split_seeds": sum(1 for v in by_row.values() if len(v) > 1),
                             "real_output_split_seeds": sum(1 for v in real_parts.values() if len(v) > 1)}
    chk("7с: все прогоны одного сида попадают в одну часть (план с разным числом сидов у условий и настоящий вывод); "
        "разбиение по номеру строки (мутант) сиды разрывает",
        all(len(v) == 1 for v in by_seed.values()) and any(len(v) > 1 for v in by_row.values())
        and len(real_parts) > 1 and all(len(v) == 1 for v in real_parts.values()),
        "если пара одного сида считается на разных машинах, точные тождества могут не сойтись из-за процессора, а не кода")
    # 8е. веса конечны, а квадраты норм уже переполнены: так упали два прогона пилота А (mult, sigma 0,8, alpha 0,01)
    def walk_stub(pop):
        return np.cos(np.arange(pop.shape[0]) * 1.7)  # награды не зависят от весов: чистое мультипликативное блуждание

    walk = []
    for seed in (9000, 9001, 9002):
        cfg_w = base_cfg(arm="mult", sigma=0.8, alpha=20.5, pairs=8, generations=3000, eval_every=1)
        try:
            with np.errstate(all="ignore"):
                rw = oc.run(cfg_w, seed, fitness_stub=walk_stub)
            walk.append({"seed": seed, "error": None, "diverged_at": rw["diverged_at"],
                         "rho_all_finite": bool(np.all(np.isfinite(rw["rec"]["rho"]))),
                         "max_abs_weight": float(np.max(np.abs(rw["theta"])))})
        except Exception as exc:  # первая редакция ядра падала здесь на сиде 9001
            walk.append({"seed": seed, "error": "%s: %s" % (type(exc).__name__, exc)})
    info["multiplicative_walk"] = walk
    chk("8е: мультипликативное блуждание весов (веса конечны, квадраты норм переполняются) записывается как расходимость: "
        "исключения нет, diverged_at стоит, все записанные ρ — числа (3 сида)",
        all(w["error"] is None and w["diverged_at"] is not None and w["rho_all_finite"] for w in walk),
        "если расходимость ловится только по нечисловым весам, счёт баланса падает с ошибкой на конечных, но огромных "
        "весах — как в пилоте А")
    # 8ж. прямые входы: квадраты норм переполнены, обнулены, нормы блоков очень разные
    th0 = oc.init_theta(np.random.default_rng(5))
    rho0 = oc.balance(th0)[0]

    def scaled(k_in, k_out):
        p = {name: v.copy() for name, v in oc.split(th0).items()}
        p["W1"] *= k_in
        p["b1"] *= k_in
        p["W2"] *= k_out
        return oc.join(p)

    th_over, th_zero, th_wide = scaled(1.0, 1e160), scaled(1e-170, 1.0), scaled(1e-100, 1e100)
    try:
        rho_wide = oc.balance(th_wide)[0]
    except Exception as exc:  # первая редакция: логарифм отношения, обнулившегося при конечных нормах
        rho_wide = "%s: %s" % (type(exc).__name__, exc)
    info["norm_inputs"] = {"ok_plain": oc.norms_ok(th0), "ok_overflow": oc.norms_ok(th_over), "ok_zero": oc.norms_ok(th_zero),
                           "ok_wide": oc.norms_ok(th_wide), "weights_finite": bool(np.all(np.isfinite(th_over))),
                           "rho_wide_minus_expected": (rho_wide - (rho0 - math.log(1e100)) if isinstance(rho_wide, float)
                                                       else rho_wide)}
    chk("8ж: проверка норм отвечает «нет» на переполненный квадрат нормы (веса конечны) и на обнулённый, «да» — на обычные веса "
        "и на нормы блоков, разные в 1e200 раз; баланс на таких весах считается и равен ожидаемому (1e-9)",
        oc.norms_ok(th0) and not oc.norms_ok(th_over) and not oc.norms_ok(th_zero) and oc.norms_ok(th_wide)
        and bool(np.all(np.isfinite(th_over))) and isinstance(rho_wide, float)
        and abs(rho_wide - (rho0 - math.log(1e100))) < 1e-9,
        "если баланс считается логарифмом отношения норм, на конечных нормах, разных в 1e200 раз и больше, отношение обнуляется "
        "и счёт падает")
    m1 = os.path.getmtime(os.path.join(d1, "runs_part0of2.json"))
    again = call("run_orbit.py", p1, d1, "--part", "0/2", "--workers", "1")
    chk("8б: продолжение с места: повторный запуск готовой части её не пересчитывает (файл не тронут, код 0)",
        again.returncode == 0 and "пропуск" in again.stdout and os.path.getmtime(os.path.join(d1, "runs_part0of2.json")) == m1,
        "если готовность не проверяется по хешам плана и ядра, перезапуск задания пересчитает всё или пропустит чужое")
    d3 = os.path.join(out_dir, "dry_empty")
    empty = call("run_orbit.py", p1, d3, "--part", "39/40", "--workers", "1")
    fe = load(d3, 39, 40)
    chk("8в: пустая часть (номер больше числа прогонов) даёт правильный файл без прогонов и код 0",
        empty.returncode == 0 and fe["runs"] == [] and fe["error"] is None,
        "если пустой список ломает пул процессов или запись, задание с лишней частью упало бы")
    bad_plan = {"stage": "dry_bad", "runs": [dict(plan["runs"][0]), dict(plan["runs"][1])]}
    bad_plan["runs"][1] = dict(bad_plan["runs"][1], cfg=dict(bad_plan["runs"][1]["cfg"], arm="нет такого"))
    pb = os.path.join(out_dir, "plan_dry_bad.json")
    json.dump(bad_plan, open(pb, "w", encoding="utf-8"), ensure_ascii=False)
    d4 = os.path.join(out_dir, "dry_bad")
    rb = call("run_orbit.py", pb, d4, "--part", "0/1", "--workers", "1")
    fb = load(d4, 0, 1)
    chk("8г: ошибка прогона видна: код выхода 1, поле error не пусто, partial = true, верный прогон той же части сохранён",
        rb.returncode == 1 and fb["error"] and fb["partial"] is True
        and sum(1 for r in fb["runs"] if "run_error" not in r) == 1,
        "если исключение глотается, часть с ошибкой выглядела бы готовой")
    rs = subprocess.run([py, os.path.join(ROOT, "tools", "raw_status.py"), d1, d4], capture_output=True, text=True)
    leak = any(w in rs.stdout for w in ('"eval"', "theta_sha", '"rho"'))
    chk("8д: tools/raw_status.py читает папки вывода (commit, error, versions, seconds) и не печатает наград",
        rs.returncode == 0 and "commit" in rs.stdout and not leak,
        "если поля верхнего уровня названы иначе, сводка до анализа была бы пустой; если бы в неё попали награды, "
        "замок на сырой вывод не работал бы")
    info["raw_status_lines"] = len(rs.stdout.splitlines())

    res = {"script": "experiments/2026-12-07_ORBIT-01/checks_orbit.py", "numpy": np.__version__,
           "python": sys.version.split()[0], "core_sha256": sha_file(os.path.join(HERE, "orbit_core.py")),
           "run_sha256": sha_file(os.path.join(HERE, "run_orbit.py")), "plan_sha256": sha_file(os.path.join(HERE, "make_plan.py")),
           "info": info, "checks": checks, "checks_can_fail_by": fail_modes,
           "checks_failed": [k for k, v in checks.items() if not v], "seconds": round(time.time() - t_start, 1)}
    with open(os.path.join(out_dir, "checks.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    for k, v in checks.items():
        print("%-4s %s" % ("да" if v else "НЕТ", k))
    print("не прошло: %d из %d; %.1f с" % (len(res["checks_failed"]), len(checks), res["seconds"]))
    return 1 if res["checks_failed"] else 0


if __name__ == "__main__":
    sys.exit(main())
