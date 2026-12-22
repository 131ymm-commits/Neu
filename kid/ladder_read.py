"""LADDER-01, сводка пилота (план — experiments/2026-12-15_LADDER-01/PILOT_PLAN.md, §3 и §6). Только по json заданий kid/ladder.py.
python3 kid/ladder_read.py --life L1.json ... --cause C1.json ... [--json out.json]   (--life: файлы life или пары lifeA + lifeB по сиду)
python3 kid/ladder_read.py --selftest — заглушки известного знака (трапеция с точкой 0, FT через контраст, исключения, удержание, мощность).
Пилот — не тест: здесь разброс, время, исключения по ссылке и разрыв; правило решения в тесте — по PREREG."""
import argparse, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tstat import paired_t, tq, _cdf

DELTA = .1; RET_THR = .9; CEIL = .95; FLOOR = .1; ALPHA = .025
EPS_NEG = DELTA / 2; RHO_GATE = .1  # предложение проверяющего (р3): ε R90alt = δ/2; ρ ворот = 0,1 (при FT = −δ ошибка ≤ δ/10). Числа — решение PREREG
EPS_B3 = .05; RHO_B3 = .1  # ворота В3 в симметричном log κ (проверяющий, р4 № 3): нуль |log κ| < ε, калибровка |log κ − log k| < ρ·log k. Числа — решение PREREG


def auc(y):
    """Трапеция на [0, бюджет] с точкой шага 0, нормированная на бюджет (сетка равномерная)."""
    y = np.asarray(y, float); return float(((y[1:] + y[:-1]) / 2).mean()) if len(y) > 1 else float(y[0])


def ft(ao, ar): return (ao - ar) / (1 - ar)


def _first_mean(y, target, fine):
    """Наименьшее g сетки (0, 1], где средняя кусочно-линейной кривой y на [0, g] ≥ target; нет — None."""
    y = np.asarray(y, float); g = np.linspace(0, 1, fine); yy = np.interp(g, np.linspace(0, 1, len(y)), y)
    m = np.cumsum((yy[1:] + yy[:-1]) / 2) / (fine - 1) / g[1:]; k = np.where(m >= target)[0]
    return float(g[1:][k[0]]) if len(k) else None


def kappa(y_o, y_r, fine=12001, sym=False):
    """Растяжение времени κ: средняя кривой ссылки на [0, 1/κ] бюджета равна AUC ветви (ворота R90slow наоборот).
    κ > 1 — ветвь медленнее. Равномерное ускорение правила у ветви и ссылки κ не меняет (заглушка проверяющего, р2).
    sym=False: если ветвь не медленнее ссылки — 1,0 (усечение; на нуле «свежая против свежей» пилота среднее log κ
    +0,03…+0,08, интервал выше 0 во всех трёх областях — проверяющий, р3). sym=True: ветвь быстрее — растягивается ветвь:
    средняя кривой ветви на [0, κ] равна AUC ссылки (та же модель y_o(t) = y_r(t/κ)), κ < 1, log κ(o, r) = −log κ(r, o)."""
    g1 = _first_mean(y_r, auc(y_o), fine)
    if g1 is not None and g1 < 1: return 1 / g1
    if not sym: return 1.
    g2 = _first_mean(y_o, auc(y_r), fine); return g2 if g2 is not None else 1.
def slow_gate(r90, slow, k, idx):
    """Ворота R90slow-k: (got, exp) в AUC. exp — префикс R90 [0, бюджет/k]; got — каждая k-я точка замедленной кривой:
    та же сетка времени R90, что у префикса. По всем точкам сетки разные в k раз, и у вогнутой кривой ошибка трапеции
    даёт got − exp > 0 без всякого отклонения (заглушка проверяющего, р2: до +0,096 на 13 точках, до +0,002 на 121)."""
    r90 = np.asarray(r90, float); slow = np.asarray(slow, float)
    return area_auc(slow[::k], idx), area_auc(r90[: (len(r90) - 1) // k + 1], idx)
def d_ft(ao, ar, delta=DELTA): return ao - (1 + delta) * ar + delta          # > 0 ⟺ FT ≥ −δ
def ci_raw(d, p=.95):
    """[среднее, нижняя, верхняя] двустороннего интервала уровня 2p − 1 (парный t) без округления. Решения ворот — по нему: paired_t
    округляет до 4 знаков, и граница из (0; 5·10⁻⁵) становилась нулём — ложное «не прошли» (проверяющий, р4 № 7). Округление — только в json."""
    d = np.asarray(d, float); n = len(d); m = float(d.mean())
    if n < 2: return [m, float("nan"), float("nan")]
    h = tq(p, n - 1) * float(d.std(ddof=1)) / math.sqrt(n); return [m, m - h, m + h]
def tost_two(lo, hi):
    """TOST по двум контрастам: нижняя граница 90 % lo > 0 и верхняя граница 90 % hi < 0 (α = 0,05 на сторону), по неокруглённым границам.
    Возвращает (проходит, интервалы 90 % обоих контрастов, округлённые для json)."""
    a, b = ci_raw(lo), ci_raw(hi); return bool(a[1] > 0 and b[2] < 0), paired_t(lo, .95), paired_t(hi, .95)
def tost_ft(ao, ar, eps):
    """Эквивалентность FT средних: FT > −ε ⟺ среднее d_lo > 0; FT < ε ⟺ среднее d_hi < 0 (два линейных контраста, парный t).
    Возвращает (проходит при 90 % (α = 0,05 на сторону), интервалы 90 % обоих контрастов). Проверяющий, р3."""
    ao, ar = np.asarray(ao, float), np.asarray(ar, float); lo = ao - (1 + eps) * ar + eps; hi = ao - (1 - eps) * ar - eps
    return tost_two(lo, hi)
def tost_gate(got, exp, r90, rho):
    """Ворота известной величины: |FT_got − FT_exp| < ρ·|FT_exp| ⟺ (got − exp) ± ρ·(r90 − exp) по разные стороны от 0 (exp < r90).
    Контрасты по сидам, парный t, 90 %. Проверяющий, р3."""
    got, exp, r90 = (np.asarray(v, float) for v in (got, exp, r90)); dev = got - exp; w = rho * (r90 - exp)
    return tost_two(dev + w, dev - w)
GRID_N = (20, 34, 36, 38, 40, 60)
def tost_power(V, mu, n, sims=4000, seed=0):
    """Мощность ворот TOST по пилоту: доля моделированных опытов из n сидов, где оба контраста по разные стороны от 0 (90 %, как tost_ft).
    V — пилотные значения пары контрастов по сидам (ковариация); mu — их средние в мире без смещения меры."""
    r = np.random.default_rng(seed); V = np.asarray(V, float)
    X = r.multivariate_normal(np.asarray(mu, float), np.cov(V, rowvar=False), size=(sims, n), method="svd")
    m = X.mean(1); h = tq(.95, n - 1) * X.std(1, ddof=1) / math.sqrt(n)
    return float(((m[:, 0] - h[:, 0] > 0) & (m[:, 1] + h[:, 1] < 0)).mean())
def d_ret(r, rjj, c, thr=RET_THR): return (r - c) - thr * (rjj - c)          # > 0 ⟺ доля прироста ≥ thr
# В3 (решение автора 16.12: «В3 в log κ»): вмешательство, его ссылка, его контроль (К10: у сжатия — равная порча, у переинициализации —
# случайные 25 %; у тормозов и сброса Adam контроль — база, проверки контроля нет). Ссылки — как в цикле долей закрытия.
CAUSE_ARMS = (("L_int1", "LR90nb"), ("L_int2", "LR90nb"), ("L_int3", "LR90"), ("L_int3_dmg", "LR90"), ("L_int3_up", "LR90"),
              ("L_int4", "LR90"), ("L_int4_rand", "LR90"), ("L_int5", "LR90"))
B3_HYP = (("L_int1", None), ("L_int2", None), ("L_int3", "L_int3_dmg"), ("L_int4", "L_int4_rand"), ("L_int5", None))
ALPHA_B3 = .05 / len(B3_HYP)  # Холм на 0,05 по пяти гипотезам; мощность — на уровне первого шага (у Холма не меньше)
def _betainc(a, b, x):
    """Регуляризованная неполная бета I_x(a, b): цепная дробь Лентца (перенесена из selftest 22, проверяющий, р4 № 1)."""
    if x <= 0 or x >= 1: return float(x >= 1)
    lb = math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log(1 - x)
    if x > (a + 1) / (a + b + 2): return 1 - _betainc(b, a, 1 - x)
    f, c, d = 1., 1., 0.
    for i in range(400):
        m = i // 2
        num = 1. if i == 0 else (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)) if i % 2 == 0 else -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1)))
        d = 1 + num * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300); c = 1 + num / c; c = c if abs(c) > 1e-300 else 1e-300; f *= c * d
        if abs(1 - c * d) < 1e-15: break
    return math.exp(lb) * (f - 1) / a
def logk_sym_mean(c, r, kf):
    """Средний по задачам kf симметричный log κ кривой c против кривой r (матрицы [точки × задачи]) — шкала решения В3."""
    c, r = np.asarray(c, float), np.asarray(r, float); return float(np.mean([math.log(kappa(c[:, j], r[:, j], sym=True)) for j in kf]))
def gates_b3(L, Cz, kf, eps=EPS_B3, rho=RHO_B3):
    """Ворота В3 (проверяющий, р4 № 3) в шкале решения — симметричный log κ по задачам FT области 1 (kf), TOST 90 %, границы без округления:
    нуль — LR90alt против LR90 «причины» по сидам, |среднее| < ε; калибровка — R90slow-k области 1 «жизни» против R90, |среднее − log k| < ρ·log k
    (k = 2, 4: известное растяжение времени). Без LR90alt во всех «причинах» или R90slow2/4 области 1 во всех «жизнях» — ворота не применены
    (applied = False); в тесте задание сводки тогда вердиктов В3 не пишет (PREREG §3.3)."""
    def cur(d, name, area=None): return next(x for x in d["refs"] + d.get("arms", []) if x["arm"] == name and (area is None or x.get("area") == area))["curve"]
    has0 = bool(Cz) and all(any(x["arm"] == "LR90alt" for x in d["refs"]) for d in Cz)
    hask = bool(L) and all(any(r["arm"] == f"R90slow{k}" and r.get("area") == 1 for r in d["refs"]) for d in L for k in (2, 4))
    g = {"applied": bool(has0 and hask), "eps": eps, "rho": rho}
    if not g["applied"]:
        g["note"] = "нет LR90alt в «причине» или R90slow2/4 области 1 в «жизни» — ворота не применены"; return g
    x0 = np.array([logk_sym_mean(cur(d, "LR90alt"), cur(d, "LR90"), kf) for d in Cz]); ok, lo_, hi_ = tost_two(x0 + eps, x0 - eps)
    g["null"] = {"ci90": paired_t(x0, .95), "pass": ok, "lo90": lo_, "hi90": hi_}
    for k in (2, 4):
        xk = np.array([logk_sym_mean(cur(d, f"R90slow{k}", 1), cur(d, "R90", 1), kf) for d in L]) - math.log(k); w = rho * math.log(k)
        ok, lo_, hi_ = tost_two(xk + w, xk - w)
        g[f"slow{k}"] = {"dev_ci90": paired_t(xk, .95), "log_k": round(math.log(k), 4), "pass": ok, "lo90": lo_, "hi90": hi_}
    g["failed"] = [nm for nm in ("null", "slow2", "slow4") if not g[nm]["pass"]]; return g
def p_upper(x, n):
    """Односторонний p (H1: среднее > 0) парного t по сидам; x — вектор контраста. Постоянный контраст (разброс 0; на стендах бывает,
    на сидах теста нет) — предел t → ±∞: p 0 при среднем > 0, иначе 1 (до R31 давал NaN). Меньше двух сидов — NaN (проверки нет)."""
    x = np.asarray(x, float)
    if len(x) < 2: return float("nan")
    if not x.std(ddof=1) > 0: return 0. if x.mean() > 0 else 1.
    t = float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x)))); df = len(x) - 1
    if math.isnan(t): return float("nan")
    # точный хвост: P(T > t) = ½·I_{df/(df+t²)}(df/2, ½). Прежнее 1 − _cdf(t) (Симпсон по 4001 точке на [0, t]) при t > 4000 росло
    # до 0,1 и уходило ниже нуля; у постоянного контраста из непредставимых чисел t ~ 1e16 давало p = ±3·10¹¹ (проверяющий, р4 № 1)
    p = .5 * _betainc(df / 2, .5, df / (df + t * t)) if math.isfinite(t) else 0.
    return p if t >= 0 else 1 - p
def holm(ps, alpha=.05):
    """Холм: по возрастанию p, порог alpha/(m − i); первая неотвергнутая останавливает. Возвращает список отвергнутых по исходному порядку."""
    m = len(ps); rej = [False] * m
    for i, j in enumerate(sorted(range(m), key=lambda k: ps[k])):
        if ps[j] <= alpha / (m - i): rej[j] = True
        else: break
    return rej
def decide_b2(Dvec, gates, areas, arms=("a_freeze", "g_sp"), alpha=ALPHA):
    """В2 (PREREG): способ проходит ⟺ во всех областях прошли ворота (neg — TOST ε, slow2/slow4 — TOST ρ, перенос вверх — знак) и
    все шесть контрастов (FT1–3, R0–R2) значимы: односторонний p < alpha (= нижняя граница 95 % > 0 при alpha 0,025)."""
    out = {}
    for arm in arms:
        bad_g = [k for a in areas for k in (f"neg|{a}", f"slow2|{a}", f"slow4|{a}")
                 if not gates.get(k, {}).get("tost", {}).get("pass", False)] + [f"pretrain_up|{a}" for a in areas if not gates.get(f"pretrain_up|{a}", {}).get("sign_ok", False)]
        ps = {k: p_upper(Dvec[arm][k], len(Dvec[arm][k])) for k in ("FT1", "FT2", "FT3", "R0", "R1", "R2") if k in Dvec.get(arm, {})}
        fail = [k for k, v in ps.items() if not v < alpha]; ps = {k: round(v, 6) for k, v in ps.items()}  # сравнение — до округления
        verdict = "мера не прошла ворота" if bad_g else ("проходит" if len(ps) == 6 and not fail else "не проходит")
        out[arm] = {"verdict": verdict, "p_one_sided": ps, "fail": fail, "gates_failed": bad_g, "alpha": alpha}
    return out
def power_b3(G, X, C, n, close_x=1., close_c=0., alpha=ALPHA_B3, sims=4000, seed=0, means=None):
    """Мощность правила В3 (К7) по ковариации сидов пилота. G — log κ разрыва (L_base_L3 против LR90) по сидам; X — log κ вмешательства
    против своей ссылки; C — его контроля или None. Мир: разрыв — среднее пилота g; у вмешательства остаток (1 − close_x)·g, у контроля
    (1 − close_c)·g; means=True — средние самих G, X, C (пилот). Причина — все проверки (односторонний t, уровень alpha): разрыв > 0;
    0,5·разрыв − X > 0 (закрывает ≥ ½); 0,5·разрыв − C < 0 (контроль закрывает < ½)."""
    V = np.column_stack([G, X] + ([C] if C is not None else [])); g = float(np.mean(G))
    mu = list(V.mean(0)) if means else [g, (1 - close_x) * g] + ([(1 - close_c) * g] if C is not None else [])
    Z = np.random.default_rng(seed).multivariate_normal(np.asarray(mu, float), np.cov(V, rowvar=False), size=(sims, n), method="svd")
    crit = tq(1 - alpha, n - 1); tst = lambda A: A.mean(1) / (A.std(1, ddof=1) / math.sqrt(n))
    gap = Z[..., 0]; ok = (tst(gap) > crit) & (tst(.5 * gap - Z[..., 1]) > crit)
    if C is not None: ok &= tst(.5 * gap - Z[..., 2]) < -crit
    return float(ok.mean())


def tail(y, q=.1):
    y = np.asarray(y, float); k = max(1, int(math.ceil(q * len(y)))); return float(y[-k:].mean())


def exclusions(ref_curves, chance):
    """ref_curves: список по сидам матриц [точка × задача] свежей ссылки R90; chance — угадывание по задаче.
    Возвращает (в FT, во всех мерах, таблица): AUC ≥ 0,95 — вне FT; прирост плато над угадыванием < 0,1 — вне всех мер."""
    A = np.array([[auc(np.asarray(c)[:, j]) for j in range(np.asarray(c).shape[1])] for c in ref_curves]).mean(0)
    Pl = np.array([[tail(np.asarray(c)[:, j]) for j in range(np.asarray(c).shape[1])] for c in ref_curves]).mean(0)
    keep_all = [j for j in range(len(A)) if Pl[j] - chance[j] >= FLOOR]
    keep_ft = [j for j in keep_all if A[j] < CEIL]
    return keep_ft, keep_all, [{"auc_ref": round(float(A[j]), 4), "plateau": round(float(Pl[j]), 4), "chance": round(chance[j], 4)} for j in range(len(A))]


def speed(curve, thr):
    """План §3: доля бюджета до первой точки кривой ≥ thr; не дошла — 1,0 и цензура. Возвращает (доля, решена)."""
    c = np.asarray(curve, float); k = np.where(c >= thr)[0]
    return (float(k[0] / (len(c) - 1)), True) if len(k) else (1.0, False)


def ioi_of(e, codes):
    """ИОИ по набору (план §3): (незнание, самообман) = средние по задачам 1 − точность и max(0, уверенность − точность). e — {код: [точность, уверенность]}."""
    return (float(np.mean([1 - e[str(c)][0] for c in codes])), float(np.mean([max(0., e[str(c)][1] - e[str(c)][0]) for c in codes])))


def chi2_q(p, df):
    """Квантиль χ² (нижний хвост p) без scipy: биссекция по регуляризованной неполной гамма-функции (ряд)."""
    def cdf(x):
        a, z = df / 2, x / 2
        if z <= 0: return 0.
        term = s_ = 1 / a; k = 0
        while term > 1e-15 * s_ and k < 10000: k += 1; term *= z / (a + k); s_ += term
        return s_ * math.exp(-z + a * math.log(z) - math.lgamma(a))
    lo, hi = 0., max(1., 4. * df)
    while cdf(hi) < p: hi *= 2
    for _ in range(100):
        mid = (lo + hi) / 2; lo, hi = (mid, hi) if cdf(mid) < p else (lo, mid)
    return (lo + hi) / 2


def pool_run(phases, procs=4):
    """Модель пула процессов kid/ladder.py: phases — [(ждать | None, [(имя, мин)])]; пачка подаётся, когда готово «ждать»
    (главный процесс стоит на .get()); свободный процесс берёт задачу из очереди по порядку подачи. Возвращает конец последней."""
    free = [0.] * procs; done = {}; t_sub = 0.
    for wait, items in phases:
        if wait is not None: t_sub = max(t_sub, done[wait])
        for name, dur in items:
            i = int(np.argmin(free)); st_ = max(free[i], t_sub); done[name] = st_ + dur; free[i] = st_ + dur
    return max(done.values())


CUTS = {1: ("L_base_L1", "L_base_L2"), 2: ("g_sp_noarea", "base_noarea"), 3: ("R90slow4",), 4: ("R90dmg",), 5: ("child_nb", "L_int2")}  # план §6 п. 5


def job_phases(d, cut=(), longfirst=False, te_fix=False, alt=False):
    """Фазы задания по его json (порядок подачи — как в part_life / part_cause). alt — в «причине» нет LR90alt (код пилота):
    добавить её с временем LR90, как в коде теста (р3)."""
    m = lambda x: x["sec"] / 60; drop = {a for k in cut for a in CUTS[k]}
    if d.get("part", "life") == "cause":
        dur = {x["arm"]: m(x) for x in d["refs"] + d["arms"]}
        if te_fix and "L_int3" in dur:
            for a in ("L_int4", "L_int4_rand"): dur[a] = dur["L_int3"]
        first = [("child", m(d["child"]))] + ([] if "child_nb" in drop else [("child_nb", m(d["child_nb"]))]) + [(x["arm"], dur[x["arm"]]) for x in d["refs"]]
        if alt and "LR90alt" not in dur and "LR90" in dur: first.append(("LR90alt", dur["LR90"]))
        arms = [x["arm"] for x in d["arms"] if x["arm"] != "L_int2" and x["arm"] not in drop]
        if longfirst: arms = sorted(arms, key=lambda a: -dur[a])
        ph = [(None, first), ("child", [(a, dur[a]) for a in arms])]
        if "L_int2" not in drop and any(x["arm"] == "L_int2" for x in d["arms"]): ph.append(("child_nb", [("L_int2", dur["L_int2"])]))
        return ph
    refs = [(f"{r['arm']}|{r['area']}", m(r)) for r in d["refs"] if r["arm"] not in drop]
    rest = [(x["arm"], m(x)) for x in d["chains"]] + [(x["arm"], m(x)) for x in d.get("noarea", []) if x["arm"] not in drop]
    if longfirst: rest = sorted(rest, key=lambda a: -a[1])
    return [(None, [("child", m(d["child"]))] + refs), ("child", rest)]


def time_model(raw, roof_min=7200., job_times=None):
    """Минуты раннера на сид (сумма заданий сида) по модели пула: как есть, с отсечениями §6 п. 5 нарастающим итогом, с подачей длинных
    первыми и с поправкой te (L_int4, L_int4_rand — как L_int3). Сверка модели с json — наибольшая разница по заданиям."""
    items = lambda d: [d["child"]] + d["refs"] + d.get("arms", []) + d.get("chains", []) + d.get("noarea", []) + ([d["child_nb"]] if "child_nb" in d else [])
    if not raw or not all("sec" in d and all("sec" in x for x in items(d)) for d in raw): return {"note": "нет времени по ветвям (sec) — модель не считается"}
    by_seed = {}
    for d in raw: by_seed.setdefault(d["seed"], []).append(d)
    err = max(abs(pool_run(job_phases(d)) - d["sec"] / 60) for d in raw)
    def per_seed(**kw): return float(np.mean([sum(pool_run(job_phases(d, **kw)) for d in ds) for ds in by_seed.values()]))
    rows = {"as_is": per_seed()}
    for k in CUTS: rows[f"cut_1_{k}"] = per_seed(cut=tuple(range(1, k + 1)))
    rows.update(longfirst=per_seed(longfirst=True), te_fix=per_seed(te_fix=True), te_fix_longfirst=per_seed(te_fix=True, longfirst=True),
                te_fix_cut_1_5=per_seed(te_fix=True, cut=(1, 2, 3, 4, 5)), te_fix_alt=per_seed(te_fix=True, alt=True))  # te_fix_alt — код теста
    out = {"model_err_min": round(err, 2), "jobs": len(raw), "seeds": len(by_seed),
           "per_seed_min": {k: round(v, 1) for k, v in rows.items()}, "seeds_under_roof": {k: int(roof_min // v) for k, v in rows.items()}}
    if job_times:  # время заданий раннера (GitHub, начало—конец) минус время счёта в json: накладные расходы задания
        ov = [job_times[f"{d['seed']}|{d.get('part', 'life')}"] - d["sec"] / 60 for d in raw if f"{d['seed']}|{d.get('part', 'life')}" in job_times]
        if ov:
            jps = len(raw) / len(by_seed); o = float(np.median(ov))
            out["overhead"] = {"jobs": len(ov), "median_min": round(o, 2), "min_min": round(min(ov), 2), "max_min": round(max(ov), 2), "jobs_per_seed": jps}
            out["per_seed_min_with_overhead"] = {k: round(v + o * jps, 1) for k, v in rows.items()}
            out["seeds_under_roof_with_overhead"] = {k: int(roof_min // (v + o * jps)) for k, v in rows.items()}
    return out


def area_auc(curve, idx):
    c = np.asarray(curve, float); return float(np.mean([auc(c[:, j]) for j in idx])) if idx else float("nan")


def summary_ft(ao, ar):
    ao, ar = np.asarray(ao), np.asarray(ar); d = d_ft(ao, ar)
    return {"n": len(d), "auc_o": round(float(ao.mean()), 4), "auc_r": round(float(ar.mean()), 4), "FT": round(ft(ao.mean(), ar.mean()), 4),
            "D": paired_t(d), "D_sd": round(float(d.std(ddof=1)), 4) if len(d) > 1 else None}


def power_iu(mu, S, n, sims=4000, seed=0):
    """Доля моделированных опытов из n сидов, где все компоненты проходят односторонний t на уровне ALPHA (правило пересечения)."""
    r = np.random.default_rng(seed); mu = np.asarray(mu, float); k = len(mu)
    X = r.multivariate_normal(mu, np.asarray(S, float), size=(sims, n), method="svd")
    t = X.mean(1) / (X.std(1, ddof=1) / math.sqrt(n)); crit = tq(1 - ALPHA, n - 1); ok = t > crit
    return float(ok.all(1).mean()), [round(float(v), 3) for v in ok.mean(0)]


def choose_n(mu, S, lo=20, hi=60):
    for n in range(lo, hi + 1):
        p, one = power_iu(mu, S, n)
        if p >= .8: return n, p, one
    p, one = power_iu(mu, S, hi); return hi, p, one


def merge_life(ds):
    """Склейка «жизни» по сиду: lifeA (способ (а) и ссылки размера) + lifeB (base, (г), без области, ссылки R90) = один словарь, как у life.
    base — первой цепочкой (новизна читается по ней). Детство у половин может разойтись на разных процессорах (р2 № 16):
    отпечатки и процессоры — запись (child_fp_match, cpu), не остановка; парные сравнения — внутри одной половины."""
    out, half = [], {}
    for d in ds:
        if d.get("part", "life") == "life": out.append(d)
        else: half.setdefault(d["seed"], {})[d["part"]] = d
    for seed, h in sorted(half.items()):
        if set(h) != {"lifeA", "lifeB"}: raise ValueError(f"сид {seed}: есть только {sorted(h)} — нужна пара lifeA и lifeB")
        a, b = h["lifeA"], h["lifeB"]; m = dict(b)
        m.update(part="life", refs=b["refs"] + a["refs"], chains=b["chains"] + a["chains"], noarea=b["noarea"], sec=max(a["sec"], b["sec"]),
                 sec_parts={"lifeA": a["sec"], "lifeB": b["sec"]}, cpu={"lifeA": a.get("cpu"), "lifeB": b.get("cpu")},
                 child_fp_match=a["child"]["fp"] == b["child"]["fp"], child_A=a["child"])  # R0 у (а) — от детства своей половины (р3)
        out.append(m)
    return out


def extra(out, L, Cz, meas, areas, ch, child, ftab, Dvec, gates):
    """Описательные меры и разбивки по задачам (р3 проверяющего, находки 1, 3, 4, 5, 8, 11). Решений по ним нет — только запись."""
    def ref(d, kind, a): return np.asarray(next(r for r in d["refs"] if r["arm"] == kind and r["area"] == a)["curve"], float)
    def ch_(d, arm, a): return np.asarray(next(x for x in d["chains"] if x["arm"] == arm)["areas"][a - 1]["curve"], float)
    rng3 = lambda v: [round(float(np.min(v)), 4), round(float(np.mean(v)), 4), round(float(np.max(v)), 4)]
    life_arms = [x["arm"] for x in L[0]["chains"]] if L else []
    if L:
        # задачи ссылок: AUC и хвост (прирост за последние 13 замеров) по задаче; потолок Rsize у (а) по правилу CEIL
        tl, ceil_a = {}, {}
        for a, codes in areas.items():
            for j, c in enumerate(codes):
                row = {}
                for kind in ("R90", "Rsize"):
                    cur = [ref(d, kind, a)[:, j] for d in L]
                    row[f"auc_{kind}"] = round(float(np.mean([auc(y) for y in cur])), 4)
                    row[f"tail_{kind}"] = round(float(np.mean([np.polyfit(np.arange(13), y[-13:], 1)[0] * 12 for y in cur])), 4)
                    row[f"end_{kind}"] = rng3([y[-1] for y in cur])
                tl.setdefault(str(a), {})[str(c)] = row
            ceil_a[str(a)] = [codes[j] for j in meas[a][0] if tl[str(a)][str(codes[j])]["auc_Rsize"] >= CEIL]
        out["tasks_ref"] = tl; out["ceil_Rsize_in_FT"] = ceil_a
        # нуль шкалы log κ на ссылках «жизни» (р3 № 2): R90alt против R90, задачи FT своей области; симметричный и с усечением
        out["null_logkappa_life"] = {str(a): {nm: paired_t([float(np.mean([math.log(kappa(ref(d, "R90alt", a)[:, j], ref(d, "R90", a)[:, j], sym=sy)) for j in meas[a][0]]))
                                                              for d in L]) for nm, sy in (("sym", True), ("trunc", False))}
                                     for a in areas if meas[a][0] and all(any(r["arm"] == "R90alt" and r["area"] == a for r in d["refs"]) for d in L)}
        # концы кривых ветвей по задаче (мин, среднее, макс по сидам)
        out["ends"] = {f"{arm}|{a}": {str(c): rng3([ch_(d, arm, a)[-1, j] for d in L]) for j, c in enumerate(codes)} for arm in life_arms for a, codes in areas.items()}
        # скорость (план §3): порог c + 0,9·(плато ссылки − c), плато — средний по сидам хвост ссылки своей ветви
        sp = {}
        for a, codes in areas.items():
            ka = meas[a][1]
            for arm in life_arms + ["R90", "R90alt", "Rsize"]:
                rk = "Rsize" if arm.startswith("a_") or arm == "Rsize" else "R90"; per = {}
                for j in ka:
                    c0 = ch[str(codes[j])]; P = np.mean([tail(ref(d, rk, a)[:, j]) for d in L]); thr = c0 + .9 * (P - c0)
                    v = [speed(ch_(d, arm, a)[:, j] if arm in life_arms else ref(d, arm, a)[:, j], thr) for d in L]
                    per[str(codes[j])] = [round(float(np.mean([x[0] for x in v])), 4), round(float(np.mean([x[1] for x in v])), 4)]
                if per: sp[f"{arm}|{a}"] = {"t": round(float(np.mean([v[0] for v in per.values()])), 4), "solved": round(float(np.mean([v[1] for v in per.values()])), 4), "per_task": per}
        out["speed"] = sp
        # ИОИ (план §3): незнание 1 − точность, самообман max(0, уверенность − точность), по задаче, затем средние; набор удержания
        groups = {0: list(child)} | {a: [areas[a][j] for j in meas[a][1]] for a in areas}
        io = {}
        for arm in life_arms:
            for i in areas:
                for j, codes in groups.items():
                    if not codes or j > i: continue
                    v = np.array([ioi_of(next(x for x in d["chains"] if x["arm"] == arm)["areas"][i - 1]["ret_end"]["in"], codes) for d in L])
                    io[f"{arm}|after{i}|{j}"] = [round(float(v[:, 0].mean()), 4), round(float(v[:, 1].mean()), 4)]
        out["ioi"] = io
        # удержание вне диапазона (10 цифр; описательно): доля прироста над угадыванием набора ood после области 3
        cho = L[0].get("chance_ood"); ood = {}
        has_ood = all("ood" in d["child"]["info"]["L3"]["ret"] and "ood" in x["areas"][0]["ret_end"] for d in L for x in d["chains"])
        for arm in (life_arms if has_ood else []):
            for j, codes in groups.items():
                if j == 3 or not codes: continue
                R, Rjj = [], []
                for d in L:
                    cc = next(x for x in d["chains"] if x["arm"] == arm); own = d.get("child_A", d["child"]) if arm.startswith("a_") else d["child"]
                    base = own["info"]["L3"]["ret"]["ood"] if j == 0 else cc["areas"][j - 1]["ret_end"]["ood"]
                    R.append(np.mean([cc["areas"][2]["ret_end"]["ood"][str(c)][0] for c in codes])); Rjj.append(np.mean([base[str(c)][0] for c in codes]))
                cj = float(np.mean([cho[str(c)] for c in codes])) if cho else 0.
                ood[f"{arm}|{j}"] = {"share": round(float((np.mean(R) - cj) / (np.mean(Rjj) - cj)), 4), "R": round(float(np.mean(R)), 4), "Rjj": round(float(np.mean(Rjj)), 4),
                                     "chance": round(cj, 4) if cho else None}
        out["ood_retention"] = {"note": ("угадывание набора ood есть" if cho else "в json нет chance_ood: доля без поправки на угадывание") if has_ood else "в json нет замеров ood",
                                "rows": ood}
        # чувствительность мощности (находка 5): n из сетки; ст. откл. FT × верхняя 80-процентная граница по n сидов; ст. откл. FT как у нуля R90alt
        ps = {}
        for arm in ("a_freeze", "g_sp"):
            keys = [k for k in ("FT1", "FT2", "FT3", "R0", "R1", "R2") if k in Dvec.get(arm, {})]
            if len(L) < 3 or not keys: continue
            M = np.array([Dvec[arm][k] for k in keys]).T
            if not np.isfinite(M).all(): continue
            S = np.cov(M, rowvar=False); sd = np.sqrt(np.diag(S))
            def rescale(sd_new):  # та же корреляция, новые ст. откл.; у компоненты с нулевым разбросом — только дисперсия
                f = np.where(sd > 0, sd_new / np.where(sd > 0, sd, 1.), 0.); S2 = S * np.outer(f, f)
                return S2 + np.diag(np.where(sd > 0, 0., np.asarray(sd_new, float) ** 2))
            mu = [DELTA * (1 - ftab[f"{arm}|{k[2]}"]["auc_r"]) if k.startswith("FT") else .05 * float(np.mean(Dvec[arm][f"Rjj{k[1]}"])) for k in keys]
            up = math.sqrt((len(L) - 1) / chi2_q(.2, len(L) - 1))
            sd_up = np.array([v * up if k.startswith("FT") else v for k, v in zip(keys, sd)])
            sd_null = np.array([gates[f"neg|{k[2]}"]["D_sd"] if k.startswith("FT") else v for k, v in zip(keys, sd)])
            grid = GRID_N
            ps[arm] = {"keys": keys, "sd_factor_up80": round(up, 3),
                       "pilot_cov": {str(n): round(power_iu(mu, S, n)[0], 3) for n in grid},
                       "sd_up80": {str(n): round(power_iu(mu, rescale(sd_up), n)[0], 3) for n in grid},
                       "sd_null": {str(n): round(power_iu(mu, rescale(sd_null), n)[0], 3) for n in grid}}
        out["power_sens"] = ps
        # (а) с исключением «у потолка» по своей ссылке Rsize (р3 № 4): FT по задачам FT, где AUC Rsize < CEIL; удержание — как есть
        if len(L) > 2 and "a_freeze" in Dvec:
            kown = {a: [j for j in meas[a][0] if tl[str(a)][str(codes[j])]["auc_Rsize"] < CEIL] for a, codes in areas.items()}
            keys = [k for k in ("FT1", "FT2", "FT3", "R0", "R1", "R2") if k in Dvec["a_freeze"]]; cols, mu = [], []
            for k in keys:
                if k.startswith("FT"):
                    a = int(k[2]); ao = np.array([area_auc(ch_(d, "a_freeze", a), kown[a]) for d in L]); ar = np.array([area_auc(ref(d, "Rsize", a), kown[a]) for d in L])
                    cols.append(d_ft(ao, ar)); mu.append(DELTA * (1 - ar.mean()))
                else: cols.append(np.array(Dvec["a_freeze"][k])); mu.append(.05 * float(np.mean(Dvec["a_freeze"][f"Rjj{k[1]}"])))
            M = np.array(cols).T
            if np.isfinite(M).all():
                S = np.cov(M, rowvar=False)
                out["power_own_ceiling"] = {"a_freeze": {"in_FT": {str(a): [areas[a][j] for j in v] for a, v in kown.items()}, "keys": keys,
                                                         "mu_alt": [round(float(v), 4) for v in mu], "D_mean": [round(float(v), 4) for v in M.mean(0)],
                                                         "sd": [round(float(v), 4) for v in np.sqrt(np.diag(S))],
                                                         "pilot_cov": {str(n): round(power_iu(mu, S, n)[0], 3) for n in GRID_N}}}
    if Cz:
        kf = meas[1][0]; codes1 = areas[1]
        def cur(d, name): return np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == name)["curve"], float)
        # разрыв по задачам (находки 1 и 3): G, log κ с усечением и симметричный
        gt = {}
        for j in kf:
            G = [auc(cur(d, "LR90")[:, j]) - auc(cur(d, "L_base_L3")[:, j]) for d in Cz]
            Kt = [math.log(kappa(cur(d, "L_base_L3")[:, j], cur(d, "LR90")[:, j])) for d in Cz]
            Ks = [math.log(kappa(cur(d, "L_base_L3")[:, j], cur(d, "LR90")[:, j], sym=True)) for d in Cz]
            gt[str(codes1[j])] = {"G": paired_t(G), "G_sd": round(float(np.std(G, ddof=1)), 4) if len(G) > 1 else None, "logk_trunc": paired_t(Kt), "logk_sym": paired_t(Ks),
                                  "trunc_zeros": int(sum(abs(x) < 1e-12 for x in Kt))}
        out["gap_by_task"] = gt
        # чувствительность «без задачи»: G по L1, L2, L3 без одной задачи FT
        out["gap_without"] = {str(codes1[j]): {Lx: paired_t([np.mean([auc(cur(d, "LR90")[:, i]) - auc(cur(d, f"L_base_{Lx}")[:, i]) for i in kf if i != j]) for d in Cz])
                                               for Lx in ("L1", "L2", "L3")} for j in kf} if len(kf) > 1 else {}
        # порядок усреднения: κ средней по задачам кривой
        mc = lambda d, name: cur(d, name)[:, kf].mean(1)
        out["gap_L3_logkappa_meancurve"] = {"trunc": paired_t([math.log(kappa(mc(d, "L_base_L3"), mc(d, "LR90"))) for d in Cz]),
                                            "sym": paired_t([math.log(kappa(mc(d, "L_base_L3"), mc(d, "LR90"), sym=True)) for d in Cz])}
        # скорость и доля решённых по задачам (план §3; двугорбые задачи — доля решённых, CLAUDE.md): порог от плато своей ссылки
        spc = {}
        for name in [x["arm"] for x in Cz[0]["refs"] + Cz[0]["arms"]]:
            rname = "LR90nb" if name in ("L_int1", "L_int2", "LR90nb") else "LR90"; per = {}
            for j in meas[1][1]:
                c0 = ch[str(codes1[j])]; P = np.mean([tail(cur(d, rname)[:, j]) for d in Cz]); thr = c0 + .9 * (P - c0)
                v = [speed(cur(d, name)[:, j], thr) for d in Cz]
                per[str(codes1[j])] = [round(float(np.mean([x[0] for x in v])), 4), round(float(np.mean([x[1] for x in v])), 4)]
            spc[name] = {"t": round(float(np.mean([v[0] for v in per.values()])), 4), "solved": round(float(np.mean([v[1] for v in per.values()])), 4), "per_task": per}
        out["speed_cause"] = spc
        out["ends_cause"] = {name: {str(codes1[j]): rng3([cur(d, name)[-1, j] for d in Cz]) for j in kf} for name in [x["arm"] for x in Cz[0]["refs"] + Cz[0]["arms"]]}
        # детство «причины» против «жизни» (находка 9): отпечатки L3 по сиду
        if L and all("fp" in d.get("child", {}) for d in L + Cz):
            lf = {d["seed"]: (d.get("child_A", d["child"])["fp"], d["child"]["fp"]) for d in L}
            out["child_fp_cause_vs_life"] = {str(d["seed"]): {"vs_lifeA": d["child"]["fp"] == lf[d["seed"]][0], "vs_lifeB": d["child"]["fp"] == lf[d["seed"]][1],
                                                              "cpu": d.get("cpu")} for d in Cz if d["seed"] in lf}


def read(life_files, cause_files, fixed_exclusions=None, job_times=None):
    """fixed_exclusions — {область: {"in_FT": [коды], "in_all": [коды]}} из PREREG: в тесте исключения не пересчитываются по сидам теста (р3)."""
    raw_life = [json.load(open(f)) for f in life_files]; L = merge_life(raw_life); Cz = [json.load(open(f)) for f in cause_files]
    out = {"seeds_life": [d["seed"] for d in L], "seeds_cause": [d["seed"] for d in Cz]}
    if any("child_fp_match" in d for d in L): out["child_fp_match"] = {str(d["seed"]): d.get("child_fp_match") for d in L}
    d0 = (L or Cz)[0]; areas = {int(k): v for k, v in d0["areas"].items()}; ch = d0["chance"]; child = d0["child_tasks"]
    # исключения по R90 «жизни»
    meas = {a: (list(range(len(codes))), list(range(len(codes)))) for a, codes in areas.items()}  # без «жизни» — все задачи
    for a, codes in (areas.items() if L else []):
        refs = [next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"] for d in L]
        kf, ka, tab = exclusions(refs, [ch[str(c)] for c in codes])
        if fixed_exclusions is not None:
            fx = fixed_exclusions[str(a)]; kf = [codes.index(c) for c in fx["in_FT"]]; ka = [codes.index(c) for c in fx["in_all"]]
        meas[a] = (kf, ka)
        out.setdefault("exclusions", {})[str(a)] = {"in_FT": [codes[j] for j in kf], "in_all": [codes[j] for j in ka],
                                                     "tasks": {str(codes[j]): t for j, t in enumerate(tab)}}
    # новизна: точность base до уроков области минус угадывание
    for a, codes in areas.items():
        g = [[d["chains"][0]["areas"][a - 1]["ret_start"]["in"][str(c)][0] - ch[str(c)] for c in codes] for d in L if d["chains"][0]["arm"] == "base"]
        if g:
            g = np.array(g).mean(0); out.setdefault("novelty", {})[str(a)] = {"per_task": {str(c): round(float(v), 4) for c, v in zip(codes, g)}, "mean": round(float(g.mean()), 4),
                                                                              "replace": bool(g.mean() > .1)}
    # новизна замен (р2 № 13): точность base до уроков области на задачах её замены, в тот же миг, минус угадывание
    for a in areas:
        g = [[d["chains"][0]["areas"][a - 1]["repl_start"][c][0] - ch[c] for c in d["chains"][0]["areas"][a - 1]["repl_start"]]
             for d in L if d["chains"][0]["arm"] == "base" and "repl_start" in d["chains"][0]["areas"][a - 1]]
        if g:
            codes_r = list(L[0]["chains"][0]["areas"][a - 1]["repl_start"]); g = np.array(g).mean(0)
            out.setdefault("novelty_repl", {})[str(a)] = {"per_task": {c: round(float(v), 4) for c, v in zip(codes_r, g)}, "mean": round(float(g.mean()), 4)}
    # динамика (р2 № 14): средние кривые в точках 0, 1/12, 1/4, 1/2 и конец бюджета; наклон хвоста R90; детство на L3
    dyn = {}
    def pts(c, idx):
        c = np.asarray(c, float)[:, idx].mean(1) if idx else np.full(len(c), np.nan); n = len(c) - 1
        return [float(c[int(round(q * n))]) for q in (0, 1 / 12, 1 / 4, 1 / 2, 1)]
    for a in (areas if L else []):
        ka = meas[a][1]
        for d in L:
            for x in d["chains"]: dyn.setdefault(f"{x['arm']}|{a}", []).append(pts(x["areas"][a - 1]["curve"], ka))
            for r in d["refs"]:
                if r["area"] == a: dyn.setdefault(f"{r['arm']}|{a}", []).append(pts(r["curve"], ka))
    out["dynamics_points"] = {k: [round(float(v), 4) for v in np.mean(np.array(x), 0)] for k, x in dyn.items()}
    slope = {}
    for a in (areas if L else []):
        ka = meas[a][1]; sl = []
        for d in L:
            c = np.asarray(next(r for r in d["refs"] if r["arm"] == "R90" and r["area"] == a)["curve"], float)
            y = c[:, ka].mean(1)[-13:] if ka else np.full(13, np.nan); sl.append(float(np.polyfit(np.arange(len(y)), y, 1)[0] * (len(y) - 1)))
        slope[str(a)] = paired_t(sl)  # прирост средней точности R90 за последние 13 замеров (≈ 10 % бюджета); плато — около 0
    out["R90_tail_gain"] = slope
    if L: out["child_L3_in"] = round(float(np.mean([np.mean([d["child"]["info"]["L3"]["ret"]["in"][str(c)][0] for c in child]) for d in L])), 4)
    def ref(d, kind, a): return next(r for r in d["refs"] if r["arm"] == kind and r["area"] == a)
    # FT ветвей «жизни» и ворота меры
    ftab = {}; Dvec = {}
    for arm in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"):
        for a, codes in areas.items():
            kf = meas[a][0]; ao, ar = [], []
            for d in L:
                c = next(x for x in d["chains"] if x["arm"] == arm); ao.append(area_auc(c["areas"][a - 1]["curve"], kf))
                ar.append(area_auc(ref(d, "Rsize" if arm.startswith("a_") else "R90", a)["curve"], kf))
            ftab[f"{arm}|{a}"] = summary_ft(ao, ar); Dvec.setdefault(arm, {})[f"FT{a}"] = list(d_ft(np.array(ao), np.array(ar)))
    out["FT"] = ftab
    gates = {}
    for a in (areas if L else []):  # без файлов «жизни» ворот нет
        kf = meas[a][0]
        r90 = [area_auc(ref(d, "R90", a)["curve"], kf) for d in L]
        alt = [area_auc(ref(d, "R90alt", a)["curve"], kf) for d in L]; gates[f"neg|{a}"] = summary_ft(alt, r90)
        if len(L) > 1:
            ok, lo_, hi_ = tost_ft(alt, r90, EPS_NEG); gates[f"neg|{a}"]["tost"] = {"eps": EPS_NEG, "pass": ok, "lo90": lo_, "hi90": hi_}
        if len(L) > 2:  # мощность ворот при допусках сетки: мир без смещения меры (E alt = E r90), ковариация пилота
            al_, rr_ = np.array(alt), np.array(r90)
            gates[f"neg|{a}"]["tost_power"] = {str(e): {str(n): round(tost_power(np.c_[al_ - (1 + e) * rr_ + e, al_ - (1 - e) * rr_ - e],
                                                                                      [e * (1 - rr_.mean()), -e * (1 - rr_.mean())], n), 3) for n in GRID_N}
                                               for e in (DELTA / 4, DELTA / 2, DELTA)}
        for k in (2, 4):
            ge = np.array([slow_gate(ref(d, "R90", a)["curve"], ref(d, f"R90slow{k}", a)["curve"], k, kf) for d in L]); got, exp = ge[:, 0], ge[:, 1]
            gates[f"slow{k}|{a}"] = {"FT_got": round(ft(got.mean(), np.mean(r90)), 4), "FT_exp": round(ft(exp.mean(), np.mean(r90)), 4),
                                     "dev_auc": paired_t(got - exp), "dev_sd": round(float((got - exp).std(ddof=1)), 4) if len(got) > 1 else None}
            if len(got) > 1:
                ok, lo_, hi_ = tost_gate(got, exp, r90, RHO_GATE); gates[f"slow{k}|{a}"]["tost"] = {"rho": RHO_GATE, "pass": ok, "lo90": lo_, "hi90": hi_}
            if len(got) > 2:  # мощность ворот: мир, где got = exp в среднем; ковариация пилота
                b_ = np.array(r90) - exp
                gates[f"slow{k}|{a}"]["tost_power"] = {str(ro): {str(n): round(tost_power(np.c_[got - exp + ro * b_, got - exp - ro * b_], [ro * b_.mean(), -ro * b_.mean()], n), 3)
                                                                 for n in GRID_N} for ro in (.05, .1, .2)}
        pre = []
        for d in L:
            c = np.asarray(ref(d, "R90", a)["curve"]); p0 = max(1, int(round(.1 * (len(c) - 1))))
            pre.append((area_auc(c[p0:], kf), area_auc(c[: len(c) - p0], kf)))
        pre = np.array(pre); gates[f"pretrain_up|{a}"] = {"FT": round(ft(pre[:, 0].mean(), pre[:, 1].mean()), 4), "sign_ok": bool(ft(pre[:, 0].mean(), pre[:, 1].mean()) > 0)}
    if L and any(r["arm"] == "R90dmg" for r in L[0]["refs"]):
        gates["dmg_desc|1"] = summary_ft([area_auc(ref(d, "R90dmg", 1)["curve"], meas[1][0]) for d in L], [area_auc(ref(d, "R90", 1)["curve"], meas[1][0]) for d in L])
    out["gates"] = gates
    # удержание после области 3: детство, области 1, 2 (доля прироста над угадыванием)
    rtab = {}
    groups = {0: child, 1: [areas[1][j] for j in meas[1][1]], 2: [areas[2][j] for j in meas[2][1]]}
    for arm in ("base", "a_freeze", "a_grow", "a_dup", "g_sp", "g_dmg"):
        for j, codes in groups.items():
            if not codes: continue
            cj = float(np.mean([ch[str(c)] for c in codes])); R, Rjj = [], []
            for d in L:
                cc = next(x for x in d["chains"] if x["arm"] == arm)
                own = d.get("child_A", d["child"]) if arm.startswith("a_") else d["child"]  # парное сравнение — внутри половины (р3)
                end3 = cc["areas"][2]["ret_end"]["in"]; base = own["info"]["L3"]["ret"]["in"] if j == 0 else cc["areas"][j - 1]["ret_end"]["in"]
                R.append(np.mean([end3[str(c)][0] for c in codes])); Rjj.append(np.mean([base[str(c)][0] for c in codes]))
            R, Rjj = np.array(R), np.array(Rjj); dd = d_ret(R, Rjj, cj)
            rtab[f"{arm}|{j}"] = {"share": round(float((R.mean() - cj) / (Rjj.mean() - cj)), 4), "D": paired_t(dd), "D_sd": round(float(dd.std(ddof=1)), 4) if len(dd) > 1 else None}
            Dvec[arm][f"R{j}"] = list(dd); Dvec[arm][f"Rjj{j}"] = list(Rjj - cj)
    out["retention"] = rtab
    # цена (г) в удержании детства без новой области (описательно)
    if L and L[0].get("noarea"):
        cj = float(np.mean([ch[str(c)] for c in child])); sh = {}
        for arm in ("g_sp_noarea", "base_noarea"):
            v = [np.mean([next(x for x in d["noarea"] if x["arm"] == arm)["ret_end"]["in"][str(c)][0] for c in child]) for d in L]
            r0 = [np.mean([d["child"]["info"]["L3"]["ret"]["in"][str(c)][0] for c in child]) for d in L]
            sh[arm] = round(float((np.mean(v) - cj) / (np.mean(r0) - cj)), 4)
        out["noarea_share"] = sh
    # мощность правила для (а) и (г): FT = 0, доля удержания 0,95
    pw = {}
    for arm in ("a_freeze", "g_sp"):
        keys = [k for k in ("FT1", "FT2", "FT3", "R0", "R1", "R2") if k in Dvec.get(arm, {})]
        if len(L) < 3 or not keys: continue
        M = np.array([Dvec[arm][k] for k in keys]).T
        if not np.isfinite(M).all(): pw[arm] = {"keys": keys, "note": "есть NaN (пустой список задач) — мощность не считается"}; continue
        S = np.cov(M, rowvar=False)
        mu = []
        for k in keys:
            if k.startswith("FT"): a = int(k[2]); mu.append(DELTA * (1 - ftab[f"{arm}|{a}"]["auc_r"]))
            else: mu.append(.05 * float(np.mean(Dvec[arm][f"Rjj{k[1]}"])))
        n, p, one = choose_n(mu, S); pw[arm] = {"keys": keys, "mu_alt": [round(v, 4) for v in mu], "sd": [round(float(v), 4) for v in np.sqrt(np.diag(S))], "n": n, "power": round(p, 3), "power_one": one}
    out["power"] = pw
    if L: out["decision_b2"] = decide_b2(Dvec, gates, areas)
    # причина: разрыв обучаемости и доли закрытия (описательно в пилоте)
    if Cz:
        kf = meas[1][0]
        def arm_auc(d, name): return area_auc(next(x for x in d["refs"] + d["arms"] if x["arm"] == name)["curve"], kf)
        def arm_logk(d, name, rname):
            c = np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == name)["curve"], float)
            r = np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == rname)["curve"], float)
            return float(np.mean([math.log(kappa(c[:, j], r[:, j])) for j in kf]))
        def arm_logk_sym(d, name, rname):
            c = np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == name)["curve"], float)
            r = np.asarray(next(x for x in d["refs"] + d["arms"] if x["arm"] == rname)["curve"], float)
            return float(np.mean([math.log(kappa(c[:, j], r[:, j], sym=True)) for j in kf]))
        LK = np.array([arm_logk(d, "L_base_L3", "LR90") for d in Cz]); out["gap_L3_logkappa"] = paired_t(LK)
        LKs = np.array([arm_logk_sym(d, "L_base_L3", "LR90") for d in Cz]); out["gap_L3_logkappa_sym"] = paired_t(LKs)
        if all(any(x["arm"] == "LR90alt" for x in d["refs"]) for d in Cz):  # нуль шкалы в той же постановке (р3)
            out["null_logkappa_sym"] = paired_t([arm_logk_sym(d, "LR90alt", "LR90") for d in Cz]); out["null_logkappa_trunc"] = paired_t([arm_logk(d, "LR90alt", "LR90") for d in Cz])
        G = np.array([arm_auc(d, "LR90") - arm_auc(d, "L_base_L3") for d in Cz])
        lo = float(G.mean() - tq(.975, len(G) - 1) * G.std(ddof=1) / math.sqrt(len(G))) if len(G) > 1 else float("nan")
        out["gap_L3"] = {"G": paired_t(G), "lower_raw": lo, "no_gap": bool(not lo > 0)}
        out["gap_dose"] = {Lx: paired_t([arm_auc(d, "LR90") - arm_auc(d, f"L_base_{Lx}") for d in Cz]) for Lx in ("L1", "L2", "L3")}
        cl = {}
        for name, rname in CAUSE_ARMS:
            Gi = np.array([arm_auc(d, rname) - arm_auc(d, name) for d in Cz])
            Ki = np.array([arm_logk(d, name, rname) for d in Cz]); Kis = np.array([arm_logk_sym(d, name, rname) for d in Cz])
            cl[name] = {"closure": round(float(1 - Gi.mean() / G.mean()), 4) if G.mean() else None, "D_half": paired_t(.5 * G - Gi),
                        "closure_kappa": round(float(1 - Ki.mean() / LK.mean()), 4) if LK.mean() else None, "D_half_kappa": paired_t(.5 * LK - Ki),
                        "closure_kappa_sym": round(float(1 - Kis.mean() / LKs.mean()), 4) if LKs.mean() else None, "D_half_kappa_sym": paired_t(.5 * LKs - Kis)}
        out["closure"] = cl
        # мощность В3 (план §6 п. 9; шкала — симметричный log κ, решение автора 16.12): «чистая причина» — закрытие 1, контроль 0;
        # описательно — при средних пилота
        ref_of = dict(CAUSE_ARMS); Kz = {nm: np.array([arm_logk_sym(d, nm, rf) for d in Cz]) for nm, rf in CAUSE_ARMS}
        pb = {}
        for nm, cn in B3_HYP:
            Cv = Kz[cn] if cn else None
            pb[nm] = {"ref": ref_of[nm], "control": cn,
                      "alt": {str(n): round(power_b3(LKs, Kz[nm], Cv, n), 3) for n in GRID_N},
                      "pilot_means": {str(n): round(power_b3(LKs, Kz[nm], Cv, n, means=True), 3) for n in GRID_N}}
        out["power_b3"] = {"alpha_one_sided": ALPHA_B3, "scale": "log κ симметричный, задачи FT области 1", "hyp": pb}
        # решение В3 (PREREG): гипотеза X — разрыв > 0, 0,5·разрыв − K_X > 0, у пары К10 ещё 0,5·разрыв − K_C < 0; p_X — наибольший из
        # односторонних p (пересечение); Холм на 0,05 по пяти гипотезам
        hyp = {}; pX = []
        for nm, cn in B3_HYP:
            comp = {"gap": p_upper(LKs, len(LKs)), "close_half": p_upper(.5 * LKs - Kz[nm], len(LKs))}
            if cn: comp["control_below_half"] = p_upper(Kz[cn] - .5 * LKs, len(LKs))
            pX.append(max(comp.values())); hyp[nm] = {"control": cn, "p": {k: round(v, 6) for k, v in comp.items()}, "p_X": round(pX[-1], 6)}
        rej = holm(pX)  # Холм — по p до округления
        gb3 = gates_b3(L, Cz, kf); out["gates_b3"] = gb3; blocked = gb3["applied"] and bool(gb3["failed"])  # р4 № 3: провал ворот — вердиктов нет
        for (nm, _), r_ in zip(B3_HYP, rej): hyp[nm]["verdict"] = "мера не прошла ворота" if blocked else ("причина" if r_ else "не доказано")
        out["decision_b3"] = {"alpha_family": .05, "method": "Холм", "scale": "log κ симметричный, задачи FT области 1", "gates_applied": gb3["applied"],
                              "gates_failed": gb3.get("failed", []), "hyp": hyp}
        pz = {}
        for d in Cz:
            for x in d["refs"][:1] + d["arms"]: pz.setdefault(x["arm"], []).append(auc(x["probe"]))
            pz.setdefault("child_nb_L3", []).append(auc(d["child_nb"]["probe"]))
        out["probe_auc"] = {k: round(float(np.mean(v)), 4) for k, v in pz.items()}
    extra(out, L, Cz, meas, areas, ch, child, ftab, Dvec, gates)
    # время
    out["time_model"] = time_model(raw_life + Cz, job_times=job_times)
    out["time_min"] = {"life": [round(d["sec"] / 60, 1) for d in L], "cause": [round(d["sec"] / 60, 1) for d in Cz]}
    if any("sec_parts" in d for d in L): out["time_min"]["life_parts"] = [{k: round(v / 60, 1) for k, v in d["sec_parts"].items()} for d in L if "sec_parts" in d]
    out["cpu"] = sorted({str(c) for d in L + Cz for c in ((d.get("cpu") or {}).values() if isinstance(d.get("cpu"), dict) else [d.get("cpu")])})
    return out


def selftest():
    ok = True
    def chk(name, c, extra=""):
        nonlocal ok; ok &= bool(c); print(("OK  " if c else "ПРОВАЛ ") + name + (f"  [{extra}]" if extra else ""))
    chk("1. трапеция: [0, 1] → 0,5; постоянная 0,7 → 0,7", abs(auc([0, 1]) - .5) < 1e-12 and abs(auc([.7] * 9) - .7) < 1e-12)
    chk("1б. точка шага 0 входит: [0, 1, 1, 1, 1] → 0,875", abs(auc([0, 1, 1, 1, 1]) - .875) < 1e-12)
    r = np.random.default_rng(0); eq = True
    for _ in range(2000):
        ao, ar = r.uniform(.3, .95, 10), r.uniform(.3, .95, 10)
        eq &= (d_ft(ao, ar).mean() > 0) == (ft(ao.mean(), ar.mean()) > -DELTA)
    chk("2. контраст D > 0 ⟺ FT средних ≥ −δ (2000 случаев)", eq)
    t = np.linspace(0, 1, 121); y = lambda tt: 1 - np.exp(-tt / .15); ar = auc(y(t))
    chk("3. знак FT: медленнее < 0, так же = 0, быстрее > 0", ft(auc(y(t / 2)), ar) < 0 and abs(ft(auc(y(t)), ar)) < 1e-12 and ft(auc(y(2 * t)), ar) > 0)
    for k in (2, 4):  # префикс ссылки — сетка в k раз реже, чем у замедленной кривой: равенство до погрешности трапеции
        e = abs(auc(y(t)[: 120 // k + 1]) - auc(y(t / k))); chk(f"3б. ожидаемая AUC замедленной ×{k} по префиксу ссылки (до 10⁻³)", e < 1e-3, f"{e:.1e}")
    cur = np.stack([np.r_[np.linspace(.5, 1, 5), np.ones(116)], np.r_[np.linspace(.1, .15, 121)], np.r_[np.linspace(.1, .9, 61), np.full(60, .9)]], 1)
    kf, ka, tab = exclusions([cur, cur], [.5, .1, .1])
    chk("4. исключения: у потолка — вне FT, у пола — вне всего", kf == [2] and ka == [0, 2], str(tab))
    chk("5. удержание: доля 0,95 → D > 0, 0,85 → D < 0; на угадывании доля 0", d_ret(.1 + .95 * .8, .9, .1) > 0 and d_ret(.1 + .85 * .8, .9, .1) < 0 and abs((.1 - .1) / (.9 - .1)) < 1e-12)
    S = np.eye(3) * 1e-4; p_hi, _ = power_iu([.05] * 3, S, 20); p0, _ = power_iu([0.] * 3, S, 20)
    chk("6. мощность: большой эффект → ≈1, нулевой → ≤ α", p_hi > .99 and p0 <= ALPHA * 1.5, f"{p_hi:.3f}, {p0:.4f}")
    pa, _ = power_iu([.004] * 3, np.eye(3) * 1e-4, 20); pb, _ = power_iu([.004] * 3, np.eye(3) * 1e-4, 60)
    chk("6б. мощность растёт с n", pb > pa, f"{pa:.3f} → {pb:.3f}")
    c = np.asarray(y(t)); p0_ = 12
    chk("7. перенос вверх из кривой ссылки: FT > 0", ft(auc(c[p0_:]), auc(c[: 121 - p0_])) > 0)
    kb = kappa(y(t / 2), y(t)); kn = kappa(y(1.5 * t / 2), y(1.5 * t))
    chk("8. κ: ветвь вдвое медленнее → κ = 2 (±1 %); ускорение правила ×1,5 у обеих κ не меняет (доля закрытия по log κ ≈ 0)",
        abs(kb - 2) < .02 and abs(1 - math.log(kn) / math.log(kb)) < .03, f"{kb:.3f}, {kn:.3f}")
    dv = []
    for n_ in (13, 121):  # точное растяжение без шума: отклонение ворот 0 на сетке сухого прогона и пилота, и у быстрой задачи
        tt = np.linspace(0, 1, n_); yf = lambda x: .1 + .85 * (1 - np.exp(-x / .01))
        for k in (2, 4):
            g_, e_ = slow_gate(yf(tt)[:, None], yf(tt / k)[:, None], k, [0]); dv.append(abs(g_ - e_))
    chk("9. ворота R90slow: точное растяжение времени → got = exp (сетки совпадают), 13 и 121 точек, k = 2 и 4", max(dv) < 1e-12, f"{max(dv):.1e}")
    # 10. склейка lifeA + lifeB = life (р2 № 16): те же цепочки, ссылки, ветви без области; base первой; несовпадение детства — запись
    arms_a, arms_b = ["a_freeze", "a_grow", "a_dup"], ["base", "g_sp", "g_dmg"]
    mk = lambda part, arms, kinds, noar, fpv: {"part": part, "seed": 5, "sec": 60., "cpu": "X", "child": {"fp": {"L3": fpv}, "info": {}},
                                              "chains": [{"arm": x} for x in arms], "refs": [{"arm": k, "area": a} for a in (1, 2, 3) for k in kinds], "noarea": [{"arm": x} for x in noar]}
    A = mk("lifeA", arms_a, ["Rsize"], [], "f1"); Bd = mk("lifeB", arms_b, ["R90", "R90alt", "R90slow2", "R90slow4"], ["g_sp_noarea", "base_noarea"], "f1")
    m = merge_life([Bd, A])[0]; m2 = merge_life([A, dict(Bd, child={"fp": {"L3": "f2"}, "info": {}})])[0]
    good = (m["chains"][0]["arm"] == "base" and sorted(x["arm"] for x in m["chains"]) == sorted(arms_a + arms_b) and len(m["refs"]) == 15
            and len(m["noarea"]) == 2 and m["child_fp_match"] and not m2["child_fp_match"])
    try: merge_life([A]); lone = False
    except ValueError: lone = True
    chk("10. склейка lifeA + lifeB: все ветви и ссылки, base первой; разное детство — запись; одна половина — ошибка", good and lone)
    # р3 проверяющего: симметричный κ, TOST, детство своей половины
    kf2 = kappa(y(2 * t), y(t), sym=True); kr = kappa(y(t), y(2 * t), sym=True); kt = kappa(y(2 * t), y(t))
    chk("11. κ симметричный: ветвь вдвое быстрее → 0,5 (±1 %); log κ(o, r) = −log κ(r, o); с усечением — 1,0",
        abs(kf2 - .5) < .005 and abs(math.log(kf2) + math.log(kr)) < .02 and kt == 1., f"{kf2:.4f}, {kr:.4f}")
    rr = np.random.default_rng(3); ar_ = rr.uniform(.5, .7, 30)
    p_eq, _, _ = tost_ft(ar_ + rr.normal(0, .002, 30), ar_, .05); p_far, _, _ = tost_ft(ar_ - .1 * (1 - ar_), ar_, .05)
    p_wide, _, _ = tost_ft(ar_ + rr.normal(0, .2, 30), ar_, .05)
    chk("12. TOST FT: FT ≈ 0 узко — проходит; FT = −0,1 — нет; шумный (накрывает 0, но широк) — нет", p_eq and not p_far and not p_wide)
    ex = .6 - .1 * (1 - .6); g_ok, _, _ = tost_gate(np.full(10, ex) + rr.normal(0, 1e-4, 10), np.full(10, ex), np.full(10, .6), .1)
    g_bad, _, _ = tost_gate(np.full(10, ex) + .02 + rr.normal(0, 1e-4, 10), np.full(10, ex), np.full(10, .6), .1)
    chk("13. ворота TOST: got = exp — проходит; got − exp = 0,02 при |exp − r90| = 0,04 (50 %) — нет", g_ok and not g_bad)
    cA = {"fp": {"L3": "fa"}, "info": {"L3": {"ret": {"in": {"0": [.5, .5]}}}}}; cB = {"fp": {"L3": "fb"}, "info": {"L3": {"ret": {"in": {"0": [.9, .9]}}}}}
    mm = merge_life([dict(Bd, child=cB), dict(A, child=cA)])[0]
    chk("14. склейка: детство lifeA сохранено (child_A) — R0 у (а) берётся от своей половины", mm.get("child_A") is cA and mm["child"] is cB)
    # автор, по р3 проверяющего: скорость, ИОИ, χ², модель пула
    chk("15. скорость: прямая 0→1 на 11 точках, порог 0,55 → 0,6 бюджета, решена; порог выше максимума → 1,0, цензура",
        speed(np.linspace(0, 1, 11), .55) == (.6, True) and speed(np.linspace(0, .5, 11), .55) == (1., False))
    chk("16. ИОИ: точность 0,8 и 0,5, уверенность 0,9 и 0,3 → незнание 0,35, самообман 0,05",
        all(abs(x - y) < 1e-12 for x, y in zip(ioi_of({"1": [.8, .9], "2": [.5, .3]}, [1, 2]), (.35, .05))))
    q = (chi2_q(.2, 9), chi2_q(.95, 9), chi2_q(.5, 1))
    chk("17. квантиль χ²: 5,380 (0,2; 9), 16,919 (0,95; 9), 0,455 (0,5; 1) — таблица", abs(q[0] - 5.380) < 2e-3 and abs(q[1] - 16.919) < 2e-3 and abs(q[2] - .455) < 2e-3, str([round(v, 3) for v in q]))
    ph = [(None, [("child", 10.), ("r1", 3.), ("r2", 3.), ("r3", 3.), ("r4", 3.)]), ("child", [("a", 5.), ("b", 5.)])]
    chk("18. модель пула: 4 процесса → 15 мин, 2 процесса → 17 мин (подача после .get(), очередь по порядку)", pool_run(ph) == 15. and pool_run(ph, 2) == 17.)
    mkc = lambda: {"part": "cause", "seed": 1, "child": {"sec": 600.}, "child_nb": {"sec": 540.}, "refs": [{"arm": n, "sec": 240.} for n in ("LR90", "LR90nb")],
                   "arms": [{"arm": n, "sec": (1200. if n.startswith("L_int4") else 300.)} for n in
                            ("L_base_L1", "L_base_L2", "L_base_L3", "L_int1", "L_int3", "L_int3_dmg", "L_int3_up", "L_int4", "L_int4_rand", "L_int5", "L_int2")]}
    dc = mkc(); dc["sec"] = pool_run(job_phases(dc)) * 60; tm = time_model([dc])
    v = tm["per_seed_min"]
    chk("19. модель времени: сверка с json 0; поправка te короче; отсечение 1 не длиннее; длинные первыми не длиннее",
        tm["model_err_min"] == 0 and v["te_fix"] < v["as_is"] and v["cut_1_1"] <= v["as_is"] and v["longfirst"] <= v["as_is"], str(v))
    # мощность ворот TOST: контрасты пары — x + c и x − c (полная корреляция); проходит ⟺ |x̄| < c − t·s/√n; формула 2Φ(c√n/σ − t) − 1
    rr2 = np.random.default_rng(7); x = rr2.normal(0, .02, 30); V = np.c_[x + .01, x - .01]; sg = float(x.std(ddof=1))
    Phi = lambda z: .5 * (1 + math.erf(z / math.sqrt(2)))
    pw = tost_power(V, [.01, -.01], 40, sims=20000); pf = 2 * Phi(.01 * math.sqrt(40) / sg - tq(.95, 39)) - 1
    p0 = tost_power(V, [0., 0.], 40); p1 = tost_power(V * .01, [.01, -.01], 40)
    chk("20. мощность ворот TOST: формула 2Φ(c√n/σ − t) − 1 (±0,03); без допуска — 0; малый разброс — 1", abs(pw - pf) < .03 and p0 == 0. and p1 > .999, f"{pw:.3f} / {pf:.3f}")
    # мощность В3 (К7): разрыв точный (g ≈ 1, σ 0,05), разброс вмешательства и контроля 0,69 — контрасты почти независимы.
    # Одна проверка — точный нецентральный t: P(T > c) = ∫ (1 − Φ(c·√(v/df) − λ)) f_χ²(v) dv (квадратура); две — произведение
    def nct_sf(c, df, lam):
        v = np.linspace(1e-9, df + 60 * math.sqrt(2 * df), 40001)
        f = np.exp((df / 2 - 1) * np.log(v) - v / 2 - (df / 2) * math.log(2) - math.lgamma(df / 2))
        y = (1 - np.array([Phi(c * math.sqrt(x / df) - lam) for x in v])) * f
        return float(np.sum((y[1:] + y[:-1]) / 2 * np.diff(v)))
    rr3 = np.random.default_rng(11); G3 = 1 + rr3.normal(0, .05, 40); X3 = rr3.normal(0, .69, 40); C3 = rr3.normal(0, .69, 40); X6 = rr3.normal(0, .3, 40)
    ex = lambda Xv, n_: nct_sf(tq(1 - ALPHA_B3, n_ - 1), n_ - 1, .5 * float(G3.mean()) * math.sqrt(n_) / float(np.std(.5 * G3 - Xv, ddof=1)))
    fx, fc, f6 = ex(X3, 20), ex(C3, 20), ex(X6, 6)
    px = power_b3(G3, X3, None, 20, sims=40000); pxc = power_b3(G3, X3, C3, 20, sims=40000); p6 = power_b3(G3, X6, None, 6, sims=40000)
    ph = power_b3(G3, X3, None, 20, close_x=.5, sims=40000); pch = power_b3(G3, X3, C3, 20, close_c=.5, sims=40000)
    Xm = X3 - X3.mean(); Cm = C3 - C3.mean() + G3.mean()
    same = power_b3(G3, Xm, Cm, 20, means=True) == power_b3(G3, Xm, Cm, 20); neg = power_b3(-G3, X3, None, 20)
    gate = power_b3(-G3, X3 - X3.mean() - 1, None, 20, means=True)  # разрыв −1, остаток −1: 0,5·разрыв − остаток = +0,5 > 0, но разрыва нет
    chk("21. мощность В3: одна проверка — точный нецентральный t при n = 20 и n = 6 (±0,012); с контролем — произведение (±0,02); закрытие ровно ½ "
        "у вмешательства или у контроля — не выше уровня 0,01 (+0,005); средние пилота = мир «чистой причины» при тех же средних; разрыв < 0 — 0, "
        "даже когда остаток проходит",
        abs(px - fx) < .012 and abs(p6 - f6) < .012 and abs(pxc - fx * fc) < .02 and ph <= .015 and pch <= .015 and same and neg == 0. and gate == 0.,
        f"{px:.3f} / {fx:.3f}; n 6: {p6:.3f} / {f6:.3f}; {pxc:.3f} / {fx * fc:.3f}; ½: {ph:.4f}, {pch:.4f}; {same}; {neg}; {gate}")
    # p односторонний — вторым способом: P(T > t) = ½·I_{df/(df+t²)}(df/2, ½) (неполная бета, цепная дробь Лентца)
    rr4 = np.random.default_rng(5); worst = 0.
    for n_, m_ in ((10, .3), (10, -.2), (60, .05), (60, -.4), (20, 0.), (5, 1.5)):
        z = rr4.normal(0, 1, n_); z = (z - z.mean()) / z.std(ddof=1); x = m_ + .7 * z; t = m_ * math.sqrt(n_) / .7; df = n_ - 1
        ref = (1 - _cdf(t, df)) if t >= 0 else _cdf(-t, df); worst = max(worst, abs(p_upper(x, n_) - ref))  # опора — прежний путь (точен при |t| < 1000)
    hl = (holm([.01, .04, .03, .005, .2]), holm([.001, .02, .011, .5, .0124]), holm([.011, .012, .04, .045, .05]))
    chk("22. p односторонний = интеграл плотности t (до 1e-8); Холм: остановка на первой неотвергнутой, пороги 0,05/(m − i)", worst < 1e-8 and
        hl == ([True, False, False, True, False], [True, True, True, False, True], [False] * 5), f"{worst:.2e}; {hl}")
    # В2: проходит ⟺ ворота и шесть контрастов; p < 0,025 ⟺ нижняя граница 95 % > 0
    rr5 = np.random.default_rng(6); Dg = {"m": {k: list(.05 + rr5.normal(0, .01, 30)) for k in ("FT1", "FT2", "FT3", "R0", "R1", "R2")}}
    Gt = {f"{g}|{a}": {"tost": {"pass": True}} for a in (1, 2, 3) for g in ("neg", "slow2", "slow4")} | {f"pretrain_up|{a}": {"sign_ok": True} for a in (1, 2, 3)}
    v1 = decide_b2(Dg, Gt, (1, 2, 3), arms=("m",))["m"]["verdict"]
    z2 = rr5.normal(0, 1, 30); z2 = (z2 - z2.mean()) / z2.std(ddof=1)  # среднее ровно 0 → p = ½ (случайное N(0; 0,01) давало p 0,022 < 0,025)
    Dg2 = {"m": dict(Dg["m"], FT2=list(.01 * z2))}; d2 = decide_b2(Dg2, Gt, (1, 2, 3), arms=("m",))["m"]
    Gt2 = dict(Gt, **{"slow4|3": {"tost": {"pass": False}}}); v3 = decide_b2(Dg, Gt2, (1, 2, 3), arms=("m",))["m"]
    Gt3 = dict(Gt, **{"pretrain_up|2": {"sign_ok": False}}); v4 = decide_b2(Dg, Gt3, (1, 2, 3), arms=("m",))["m"]["verdict"]
    v5 = decide_b2(Dg, {}, (1, 2, 3), arms=("m",))["m"]  # ворот нет вовсе — не прошли (а не «прошли по умолчанию»)
    v6 = decide_b2({"m": {k: v for k, v in Dg["m"].items() if k != "R2"}}, Gt, (1, 2, 3), arms=("m",))["m"]["verdict"]  # нет контраста — не проходит
    eqv = True
    for _ in range(400):
        x = rr5.normal(rr5.uniform(-.01, .02), .02, 20); h_ = tq(.975, 19) * x.std(ddof=1) / math.sqrt(20); lo = x.mean() - h_
        if abs(lo) > 1e-9: eqv &= (p_upper(x, 20) < ALPHA) == (lo > 0)
    chk("23. В2: всё значимо и ворота — «проходит»; FT2 около 0 — «не проходит» с FT2; провал ворот slow4|3 или переноса вверх — «мера не прошла ворота»; "
        "ворот нет — все 12 не прошли; нет контраста R2 — «не проходит»; p < 0,025 ⟺ нижняя граница 95 % > 0 (400 случаев)",
        v1 == "проходит" and d2["verdict"] == "не проходит" and "FT2" in d2["fail"] and v3["verdict"] == "мера не прошла ворота" and v3["gates_failed"] == ["slow4|3"]
        and v4 == "мера не прошла ворота" and v5["verdict"] == "мера не прошла ворота" and len(v5["gates_failed"]) == 12 and v6 == "не проходит" and eqv,
        f"{v1}; {d2['verdict']} {d2['fail']}; {v3['verdict']} {v3['gates_failed']}; {v4}; {v5['verdict']} {len(v5['gates_failed'])}; {v6}; {eqv}")
    zz = np.random.default_rng(8).normal(0, 1, 10); zz = (zz - zz.mean()) / zz.std(ddof=1); pl = [p_upper(tv / math.sqrt(10) + zz, 10) for tv in (1e3, 4.5e3, 9.7e3, 1.5e4, 1e7)]
    pc = (p_upper([.2] * 3, 3), p_upper([-.2] * 3, 3))
    chk("24. p односторонний при большом t: не растёт, в [0, 1], < 1e-9 при t ≥ 1000; постоянный контраст из 0,2 (разброс ~1e-17) — p 0 и 1 (проверяющий, р4 № 1)",
        all(0 <= v < 1e-9 for v in pl) and all(b_ <= a_ + 1e-12 for a_, b_ in zip(pl, pl[1:])) and pc[0] < 1e-9 and 1 - 1e-9 < pc[1] <= 1, f"{pl}; {pc}")
    # решения ворот — по неокруглённым границам (проверяющий, р4 № 7): граница 90 % ровно ±1e-5; 90 %, а не 95 %; интервалы в json — округлённые
    zz = np.random.default_rng(9).normal(0, 1, 20); zz = (zz - zz.mean()) / zz.std(ddof=1); h90, h95 = (tq(q_, 19) * .01 / math.sqrt(20) for q_ in (.95, .975))
    lo_b = lambda b: b + h90 + .01 * zz; hi_b = lambda b: b - h90 + .01 * zz; far = -1 + .01 * zz          # нижняя (верхняя) граница 90 % ровно b
    tt_ = [tost_two(lo_b(1e-5), far)[0], tost_two(lo_b(-1e-5), far)[0], tost_two(-far, hi_b(-1e-5))[0], tost_two(-far, hi_b(1e-5))[0],
           tost_two(lo_b(.5 * (h95 - h90)), far)[0]]
    ar_ = .5 + .02 * zz; ft_ = [tost_ft(lo_b(b_) + 1.05 * ar_ - .05, ar_, .05)[0] for b_ in (1e-5, -1e-5)]  # нижний контраст FT > −ε у границы
    js = tost_two(lo_b(1e-5), far); rnd = js[1] == paired_t(lo_b(1e-5), .95) and js[2] == paired_t(far, .95) and abs(ci_raw(lo_b(1e-5))[1] - 1e-5) < 1e-12
    chk("25. ворота TOST — по неокруглённым границам: нижняя 90 % +1e-5 проходит, −1e-5 нет; верхняя −1e-5 проходит, +1e-5 нет; между 90 % и 95 % — "
        "проходит (уровень 90 %); tost_ft у границы так же; в json — интервалы paired_t (р4 № 7)", tt_ == [True, False, True, False, True] and ft_ == [True, False] and rnd,
        f"{tt_}; {ft_}; {rnd}")
    print("ИТОГ:", "всё прошло" if ok else "ЕСТЬ ПРОВАЛЫ"); return ok


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("--life", nargs="*", default=[]); ap.add_argument("--cause", nargs="*", default=[])
    ap.add_argument("--json"); ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--fixed-exclusions", help="json {область: {in_FT: [коды], in_all: [коды]}} из PREREG (тест: исключения не пересчитываются)")
    ap.add_argument("--job-times", help="json {\"jobs\": {\"<сид>|<часть>\": минуты задания раннера}} — накладные расходы в модели времени"); a = ap.parse_args()
    if a.selftest: sys.exit(0 if selftest() else 1)
    fx = json.load(open(a.fixed_exclusions)) if a.fixed_exclusions else None
    jt = json.load(open(a.job_times))["jobs"] if a.job_times else None
    res = read(a.life, a.cause, fx.get("exclusions", fx) if fx else None, jt)
    if a.json: json.dump(res, open(a.json, "w"), ensure_ascii=False, indent=1)
    print(json.dumps(res, ensure_ascii=False, indent=1))
