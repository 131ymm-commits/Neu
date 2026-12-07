# -*- coding: utf-8 -*-
"""ORBIT-01 (КВ-2): ядро опыта «симметрия × алгоритм».

Задача — маятник с подъёмом (свой векторный код динамики; сверка с gymnasium Pendulum-v1 — в checks_orbit.py).
Сеть-политика 3–16–16–1. Правда — суммарная награда среды на закрытом наборе начальных состояний.
Преобразования, не меняющие функцию сети:
  scale — входящие веса и пороги первого скрытого слоя умножены на lam, веса второго слоя разделены на lam (ReLU);
  perm  — перестановка нейронов двух скрытых слоёв (длины сохраняет);
  flip  — отражение знаков у половины нейронов каждого скрытого слоя (tanh; длины сохраняет).
Правила мутации (зеркальные пары, шаг среднего один для всех — см. run):
  iso  — delta = sigma * eps                         (простая эволюционная стратегия, награды без нормировки);
  diag — delta = sig_i * eps_i, sig_i подстраивается (PGPE: Sehnke 2013, ур. 9–10; Toklu и др. 2020, алгоритм 1);
  smg  — delta = sigma * eps / s, s — чувствительность выхода к весу (SM-G-ABS: Lehman и др. 2017);
  mult — delta = sigma * |theta| * eps               (относительная мутация: шаг веса в долях его величины);
  norm — delta = sigma * rms(блок) * eps             (шум по норме блока весов: Li и др. 2017, Bisla и др. 2022).
Правила smg, mult и norm ковариантны к scale: при lam — степени двойки их траектория в точке lam равна преобразованной
траектории в точке 1 бит в бит (это точный контроль кода, а не результат). У diag то же верно, если начальную sig
преобразовать вместе с точкой (sig_init = "cov").
Случайные потоки раздельные: начальная сеть, шум мутаций, начальные состояния обучения, опорные состояния, преобразование.
"""
import hashlib
import math
import time

import numpy as np

H = 16
OBS = 3
SIZES = (("W1", (H, OBS)), ("b1", (H,)), ("W2", (H, H)), ("b2", (H,)), ("W3", (H,)), ("b3", (1,)))
FAN_IN = {"W1": OBS, "b1": OBS, "W2": H, "b2": H, "W3": H, "b3": H}
OFF = {}
_n = 0
for _name, _shp in SIZES:
    _size = int(np.prod(_shp))
    OFF[_name] = (_n, _n + _size, _shp)
    _n += _size
P_TOTAL = _n  # 353
N_IN = OFF["b1"][1] - OFF["W1"][0]   # 64: веса и пороги первого скрытого слоя
N_OUT = OFF["W2"][1] - OFF["W2"][0]  # 256: веса второго слоя

SEED_BASE = 20261207
G_ACC, MASS, LENGTH, DT, MAX_SPEED, MAX_TORQUE = 10.0, 1.0, 1.0, 0.05, 8.0, 2.0
EPISODE_STEPS = 200
EVAL_STATES = 64
REF_STATES = 128
SMG_CAP = 10.0
DIAG_CLIP = 0.2


def split(theta):
    """theta (..., P) -> словарь массивов с хвостовыми формами слоёв (виды, без копии)."""
    out = {}
    for name, (a, b, shp) in OFF.items():
        out[name] = theta[..., a:b].reshape(theta.shape[:-1] + shp)
    return out


def join(parts):
    lead = parts["W1"].shape[:-2]
    return np.concatenate([parts[name].reshape(lead + (-1,)) for name, _ in SIZES], axis=-1)


def init_theta(rng):
    """Равномерно в ±1/sqrt(число входов слоя) для весов и порогов: пороги не нулевые (нужно правилу mult)."""
    chunks = []
    for name, shp in SIZES:
        bound = 1.0 / math.sqrt(FAN_IN[name])
        chunks.append(rng.uniform(-bound, bound, size=int(np.prod(shp))))
    return np.concatenate(chunks)


def act_fn(z, act):
    if act == "relu":
        return np.maximum(z, 0.0)
    if act == "tanh":
        return np.tanh(z)
    raise ValueError(act)


def act_grad(z, h, act):
    if act == "relu":
        return (z > 0).astype(float)
    if act == "tanh":
        return 1.0 - h * h
    raise ValueError(act)


def policy_out(parts, obs, act):
    """parts — слои с ведущей осью членов M; obs (M, E, 3) -> выход до обрезки (M, E)."""
    z1 = np.einsum("mhk,mek->meh", parts["W1"], obs) + parts["b1"][:, None, :]
    h1 = act_fn(z1, act)
    z2 = np.einsum("mjh,meh->mej", parts["W2"], h1) + parts["b2"][:, None, :]
    h2 = act_fn(z2, act)
    return np.einsum("mj,mej->me", parts["W3"], h2) + parts["b3"]


def angle_normalize(x):
    return ((x + np.pi) % (2 * np.pi)) - np.pi


def env_step(th, thd, u):
    """Один шаг маятника (как gymnasium Pendulum-v1): возвращает новое состояние и стоимость шага."""
    u = np.clip(u, -MAX_TORQUE, MAX_TORQUE)
    cost = angle_normalize(th) ** 2 + 0.1 * thd ** 2 + 0.001 * u ** 2
    thd_new = thd + (3 * G_ACC / (2 * LENGTH) * np.sin(th) + 3.0 / (MASS * LENGTH ** 2) * u) * DT
    thd_new = np.clip(thd_new, -MAX_SPEED, MAX_SPEED)
    th_new = th + thd_new * DT
    return th_new, thd_new, cost


def rollout(theta, th0, thd0, act, steps=EPISODE_STEPS):
    """theta (M, P); th0, thd0 (E,) общие для всех членов -> суммарная награда (M, E)."""
    parts = split(theta)
    m = theta.shape[0]
    th = np.broadcast_to(th0, (m, th0.size)).copy()
    thd = np.broadcast_to(thd0, (m, thd0.size)).copy()
    total = np.zeros((m, th0.size))
    for _ in range(steps):
        obs = np.stack([np.cos(th), np.sin(th), thd], axis=-1)
        u = policy_out(parts, obs, act)
        th, thd, cost = env_step(th, thd, u)
        total -= cost
    return total


def eval_states():
    """Закрытый набор начальных состояний для правды: один на весь опыт, в обучении не участвует."""
    rng = np.random.default_rng(np.random.SeedSequence([SEED_BASE, 777]))
    return rng.uniform(-np.pi, np.pi, EVAL_STATES), rng.uniform(-1.0, 1.0, EVAL_STATES)


def eval_return(theta, act):
    th0, thd0 = eval_states()
    return float(rollout(theta[None, :], th0, thd0, act).mean())


# --- преобразования симметрии

def t_scale(theta, lam):
    p = {k: v.copy() for k, v in split(theta).items()}
    p["W1"] *= lam
    p["b1"] *= lam
    p["W2"] /= lam
    return join(p)


def t_perm(theta, rng):
    p = split(theta)
    p1, p2 = rng.permutation(H), rng.permutation(H)
    q = {"W1": p["W1"][p1, :], "b1": p["b1"][p1], "W2": p["W2"][p2, :][:, p1], "b2": p["b2"][p2],
         "W3": p["W3"][p2], "b3": p["b3"].copy()}
    return join(q)


def t_flip(theta, rng):
    p = split(theta)
    s1, s2 = np.ones(H), np.ones(H)
    s1[rng.permutation(H)[: H // 2]] = -1.0
    s2[rng.permutation(H)[: H // 2]] = -1.0
    q = {"W1": p["W1"] * s1[:, None], "b1": p["b1"] * s1, "W2": p["W2"] * s2[:, None] * s1[None, :],
         "b2": p["b2"] * s2, "W3": p["W3"] * s2, "b3": p["b3"].copy()}
    return join(q)


def scale_vector(lam):
    """Множители преобразования scale по координатам: lam у W1 и b1, 1 / lam у W2, 1 у остальных."""
    g = np.ones(P_TOTAL)
    g[OFF["W1"][0]: OFF["b1"][1]] = lam
    g[OFF["W2"][0]: OFF["W2"][1]] = 1.0 / lam
    return g


def theta_sha(theta):
    return hashlib.sha256(np.ascontiguousarray(theta, dtype=np.float64).tobytes()).hexdigest()


def block_norms(theta):
    """Квадраты норм двух блоков, между которыми действует scale: (|W1|^2 + |b1|^2, |W2|^2)."""
    p = split(theta)
    with np.errstate(over="ignore", invalid="ignore"):
        n_in = float(np.sum(p["W1"] ** 2) + np.sum(p["b1"] ** 2))
        n_out = float(np.sum(p["W2"] ** 2))
    return n_in, n_out


def norms_ok(theta):
    """Оба квадрата норм конечны и больше нуля. Иначе прогон считается расходившимся: веса могут быть ещё конечны,
    а их квадраты уже переполнены или обнулены. Первая редакция ловила только нечисловые веса и на таких весах
    падала с ошибкой в balance (пилот А, ERRORS № 361)."""
    n_in, n_out = block_norms(theta)
    return math.isfinite(n_in) and math.isfinite(n_out) and n_in > 0.0 and n_out > 0.0


def balance(theta):
    """rho = 1/4 (ln(|W1|^2 + |b1|^2) - ln |W2|^2): под scale сдвигается на ln lam.
    Разность логарифмов, а не логарифм отношения: отношение двух конечных норм может переполниться или обнулиться."""
    n_in, n_out = block_norms(theta)
    return 0.25 * (math.log(n_in) - math.log(n_out)), n_in, n_out


# --- чувствительность для SM-G-ABS

def ref_states(rng):
    th = rng.uniform(-np.pi, np.pi, REF_STATES)
    thd = rng.uniform(-MAX_SPEED, MAX_SPEED, REF_STATES)
    return np.stack([np.cos(th), np.sin(th), thd], axis=-1)


def sensitivity(theta, x, act):
    """Средний по опорным состояниям модуль производной выхода (до обрезки) по каждому параметру."""
    p = split(theta)
    z1 = x @ p["W1"].T + p["b1"]
    h1 = act_fn(z1, act)
    z2 = h1 @ p["W2"].T + p["b2"]
    h2 = act_fn(z2, act)
    d2 = p["W3"][None, :] * act_grad(z2, h2, act)            # (R, H): d out / d z2
    d1 = (d2 @ p["W2"]) * act_grad(z1, h1, act)              # (R, H): d out / d z1
    g = {"W1": np.abs(d1[:, :, None] * x[:, None, :]).mean(0), "b1": np.abs(d1).mean(0),
         "W2": np.abs(d2[:, :, None] * h1[:, None, :]).mean(0), "b2": np.abs(d2).mean(0),
         "W3": np.abs(h2).mean(0), "b3": np.ones(1)}
    return np.concatenate([g[name].reshape(-1) for name, _ in SIZES])


def smg_scale(theta, x, act, floor=None):
    """Множитель мутации 1/s с потолком по блоку: SMG_CAP медиан конечных значений блока (ковариантно к scale).
    floor (абсолютный нижний предел s) нужен только заведомо сломанному варианту в проверках: он ковариантность ломает."""
    s = sensitivity(theta, x, act)
    if floor is not None:
        s = np.maximum(s, floor)
    with np.errstate(divide="ignore"):
        inv = np.where(s > 0, 1.0 / s, np.inf)
    out = np.empty_like(inv)
    for name, (a, b, _) in OFF.items():
        blk = inv[a:b]
        fin = blk[np.isfinite(blk)]
        cap = SMG_CAP * float(np.median(fin)) if fin.size else 0.0
        out[a:b] = np.minimum(blk, cap)
    return out


def block_rms(theta):
    """Корень из среднего квадрата по блоку (W1, b1, W2, b2, W3, b3), разложенный по координатам."""
    out = np.empty(P_TOTAL)
    for name, (a, b, _) in OFF.items():
        out[a:b] = math.sqrt(float(np.mean(theta[a:b] ** 2)))
    return out


def centered_ranks(f):
    """Ранги от худшего к лучшему, линейно в [-0,5; 0,5] (Toklu и др. 2020, §2: приём Ha)."""
    order = np.argsort(f, kind="stable")
    r = np.empty(f.size)
    r[order] = np.arange(f.size)
    return r / (f.size - 1) - 0.5


# --- один прогон

def make_theta0(seed, act, transform, lam):
    theta = init_theta(np.random.default_rng(np.random.SeedSequence([SEED_BASE, seed, 0])))
    rng_t = np.random.default_rng(np.random.SeedSequence([SEED_BASE, seed, 4]))
    if transform == "none":
        pass
    elif transform == "scale":
        if act != "relu":
            raise ValueError("scale — симметрия только для relu")
        theta = t_scale(theta, lam)
    elif transform == "perm":
        theta = t_perm(theta, rng_t)
    elif transform == "flip":
        if act != "tanh":
            raise ValueError("flip — симметрия только для tanh")
        theta = t_flip(theta, rng_t)
    else:
        raise ValueError(transform)
    return theta


def run(cfg, seed, fitness_stub=None):
    """Один прогон поиска. cfg: arm, act, transform, lam, sigma, alpha, omega, pairs, episodes, generations, eval_every;
    необязательные: sig_init ("scalar" или "cov", только diag), smg_floor (только для заведомо сломанного варианта).
    fitness_stub(theta_pop) -> (M,) подменяет среду в проверках.
    Шаг среднего один для всех правил: theta += alpha / (N sigma^2) * sum_k ((f_k+ - f_k-) / 2) * delta_k."""
    t0 = time.time()
    arm, act = cfg["arm"], cfg["act"]
    n, e, gens, every = int(cfg["pairs"]), int(cfg["episodes"]), int(cfg["generations"]), int(cfg["eval_every"])
    sigma, alpha = float(cfg["sigma"]), float(cfg["alpha"])
    lam = float(cfg.get("lam", 1.0))
    theta = make_theta0(seed, act, cfg["transform"], lam)
    rng_eps = np.random.default_rng(np.random.SeedSequence([SEED_BASE, seed, 1]))
    rng_env = np.random.default_rng(np.random.SeedSequence([SEED_BASE, seed, 2]))
    x_ref = ref_states(np.random.default_rng(np.random.SeedSequence([SEED_BASE, seed, 3])))
    sig = np.full(P_TOTAL, sigma)
    if cfg.get("sig_init", "scalar") == "cov":
        if arm != "diag" or cfg["transform"] != "scale":
            raise ValueError("sig_init = cov — только для diag со scale")
        sig = sig * scale_vector(lam)
    elif cfg.get("sig_init", "scalar") != "scalar":
        raise ValueError(cfg.get("sig_init"))
    if arm not in ("iso", "diag", "mult", "smg", "norm"):
        raise ValueError(arm)
    in_sl = slice(OFF["W1"][0], OFF["b1"][1])
    out_sl = slice(OFF["W2"][0], OFF["W2"][1])
    rec = {"g": [], "eval": [], "train": [], "rho": [], "n_in": [], "n_out": [], "sig_ratio": []}
    last_train = None  # средняя награда популяции на последнем поколении; до первого поколения её нет
    diverged_at = None

    def record(g):
        rho, n_in, n_out = balance(theta)
        rec["g"].append(g)
        rec["eval"].append(eval_return(theta, act) if fitness_stub is None else float(fitness_stub(theta[None, :])[0]))
        rec["train"].append(last_train)
        rec["rho"].append(rho)
        rec["n_in"].append(n_in)
        rec["n_out"].append(n_out)
        rec["sig_ratio"].append(float(np.mean(np.log(sig[in_sl])) - np.mean(np.log(sig[out_sl]))))

    for g in range(gens):
        if g % every == 0:
            record(g)
        eps = rng_eps.standard_normal((n, P_TOTAL))
        if arm == "iso":
            delta = sigma * eps
        elif arm == "diag":
            delta = sig[None, :] * eps
        elif arm == "mult":
            delta = sigma * np.abs(theta)[None, :] * eps
        elif arm == "norm":
            delta = sigma * block_rms(theta)[None, :] * eps
        else:
            delta = sigma * smg_scale(theta, x_ref, act, cfg.get("smg_floor"))[None, :] * eps
        pop = np.concatenate([theta[None, :] + delta, theta[None, :] - delta], axis=0)
        th0 = rng_env.uniform(-np.pi, np.pi, e)
        thd0 = rng_env.uniform(-1.0, 1.0, e)
        if fitness_stub is None:
            f = rollout(pop, th0, thd0, act).mean(1)
        else:
            f = fitness_stub(pop)
        last_train = float(f.mean())
        df = (f[:n] - f[n:]) / 2.0
        new_theta = theta + (alpha / (n * sigma ** 2)) * (df @ delta)
        new_sig = sig
        if arm == "diag":
            r = centered_ranks(f)
            u = (r[:n] + r[n:]) / 2.0
            grad_sig = (u[:, None] * ((delta ** 2 - sig[None, :] ** 2) / sig[None, :])).mean(0)
            new_sig = sig + np.clip(float(cfg["omega"]) * grad_sig, -DIAG_CLIP * sig, DIAG_CLIP * sig)
        if not (np.all(np.isfinite(new_theta)) and np.all(np.isfinite(new_sig)) and np.all(new_sig > 0)
                and norms_ok(new_theta)):
            # веса или sig перестали быть числом либо квадраты норм блоков переполнены или обнулены:
            # прогон остановлен, записи — до этого поколения
            diverged_at = g
            break
        theta, sig = new_theta, new_sig
    if diverged_at is None:
        record(gens)
    return {"seed": int(seed), "cfg": cfg, "rec": rec, "theta": theta, "diverged_at": diverged_at,
            "seconds": round(time.time() - t0, 3)}
