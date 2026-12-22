"""LADDER-01, отложенная область проверяющего (PREREG §9): проверка файла области без показа его содержимого.
python3 kid/ladder_hidden_check.py <путь к файлу области>
Печатает только числа и «да/нет»: имена и формулы кандидатов не печатаются (автор кода опыта область не видит).
Требования к файлу: CANDIDATES — 8–16 пар (имя, f), f(a, b) ∈ {0, …, 9} для целых 0 ≤ a, b < 10**7, детерминированно;
choose(novelty, chance) → 2–8 различных индексов кандидатов (коды 51–58 по порядку), детерминированно.
Почти-дубли (р4 № 8 проверяющего): доля совпадений сверх угадывания κ = (совпало − p_e)/(1 − p_e), p_e = Σ_v P_f(v)·P_g(v) — с задачами
кодов 0–50 и между кандидатами; κ ≥ 0,9 — почти-дубль, файл не годен. Входы до 10 цифр — печатаются всегда; условие годности — с --len10.
Перемаркировка (арбитр 4, находка A, 16.12.2026): κ не видит перестановку меток и огрубление. Предсказуемость кандидата по одной задаче —
точность лучшего отображения её ответа в ответ кандидата; ≥ 0,95 и выше угадывания (доли частого ответа кандидата) больше чем на 0,05 —
кандидат почти функция задачи кодов 0–50 или другого кандидата, файл не годен. Почти постоянный кандидат (частый ответ ≥ 0,95) — не годен."""
import importlib.util, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ladder as LD


NEAR = .9
PRED, PRED_OVER, CONST = .95, .05, .95  # перемаркировка: предсказуемость ≥ PRED и выше угадывания на PRED_OVER; почти постоянный — частый ответ ≥ CONST


def kappa_agree(x, y):
    """Доля совпадений ответов x и y сверх угадывания по их частотам (κ Коэна для двух «оценщиков»)."""
    x, y = np.asarray(x, int), np.asarray(y, int); po = float((x == y).mean())
    pe = float(sum((x == v).mean() * (y == v).mean() for v in range(10)))
    return (1. if po >= 1 - 1e-12 else 0.) if pe >= 1 - 1e-12 else (po - pe) / (1 - pe)


def predictability(x, y):
    """(точность лучшего отображения ответа x в ответ y — для каждого значения x самый частый y; доля самого частого y — угадывание)."""
    x, y = np.asarray(x, int), np.asarray(y, int); _, xi = np.unique(x, return_inverse=True); _, yi = np.unique(y, return_inverse=True)
    cnt = np.zeros((int(xi.max()) + 1, int(yi.max()) + 1), int); np.add.at(cnt, (xi, yi), 1)
    return float(cnt.max(1).sum() / len(y)), float(cnt.sum(0).max() / len(y))


def relabel(x, y):
    """y — почти функция x сверх угадывания (перестановка меток, огрубление)."""
    p, g = predictability(x, y); return p >= PRED and p > g + PRED_OVER


def check(path, n=3000, seed=20261216, len10=False):
    spec = importlib.util.spec_from_file_location("hidden_area", path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    res = {}; C = getattr(m, "CANDIDATES", None)
    res["кандидатов"] = len(C) if isinstance(C, (list, tuple)) else None
    ok_shape = isinstance(C, (list, tuple)) and 8 <= len(C) <= 16 and all(isinstance(x, (list, tuple)) and len(x) == 2 and isinstance(x[0], str) and callable(x[1]) for x in C)
    res["вид CANDIDATES (8–16 пар имя, функция)"] = ok_shape
    if not ok_shape: return res, False
    r = np.random.default_rng(seed); T = r.integers(1, 8, n); a = [int(r.integers(0, 10 ** t)) for t in T]; b = [int(r.integers(0, 10 ** t)) for t in T]
    outs, bad_rng, bad_det = [], 0, 0
    for _, f in C:
        y = [f(x, z) for x, z in zip(a, b)]; y2 = [f(x, z) for x, z in zip(a, b)]
        bad_rng += not all(isinstance(v, (int, np.integer)) and 0 <= int(v) <= 9 for v in y); bad_det += y != y2; outs.append(np.array(y, int))
    res["ответы в 0…9 у всех"] = bad_rng == 0; res["детерминированы все"] = bad_det == 0
    known = [np.array([LD.TASK[c](x, z) for x, z in zip(a, b)], int) for c in range(len(LD.TASK))]
    res["кандидатов, совпавших с задачей кодов 0–50 на выборке"] = sum(any((o == k).all() for k in known) for o in outs)
    res["кандидатов-дублей между собой"] = sum(any((outs[i] == outs[j]).all() for j in range(i)) for i in range(len(outs)))
    res["постоянных кандидатов (один ответ)"] = sum(len(set(o.tolist())) == 1 for o in outs)
    kk = [max(kappa_agree(o, k) for k in known) for o in outs]; kc = [max([kappa_agree(outs[i], outs[j]) for j in range(len(outs)) if j != i] or [0.]) for i in range(len(outs))]
    res["наибольшая доля совпадений сверх угадывания с задачами кодов 0–50"] = round(max(kk), 3)
    res[f"почти-дублей задач кодов 0–50 (κ ≥ {NEAR})"] = sum(v >= NEAR for v in kk)
    res["наибольшая доля совпадений сверх угадывания между кандидатами"] = round(max(kc), 3)
    res[f"почти-дублей между кандидатами (κ ≥ {NEAR})"] = sum(v >= NEAR for v in kc) // 2 + sum(v >= NEAR for v in kc) % 2
    res[f"кандидатов — почти функция задачи кодов 0–50 (предсказуемость ≥ {PRED}, выше угадывания на {PRED_OVER})"] = sum(any(relabel(k, o) for k in known) for o in outs)
    res[f"кандидатов — почти функция другого кандидата (предсказуемость ≥ {PRED}, выше угадывания на {PRED_OVER})"] = sum(
        any(relabel(outs[j], outs[i]) for j in range(len(outs)) if j != i) for i in range(len(outs)))
    res[f"почти постоянных кандидатов (частый ответ ≥ {CONST})"] = sum(predictability(o, o)[1] >= CONST for o in outs)
    r10 = np.random.default_rng(seed + 1); T10 = r10.integers(8, 11, 500); a10 = [int(r10.integers(0, 10 ** t)) for t in T10]; b10 = [int(r10.integers(0, 10 ** t)) for t in T10]
    ok10 = True
    for _, f in C:
        try: y = [f(x, z) for x, z in zip(a10, b10)]; ok10 &= all(isinstance(v, (int, np.integer)) and 0 <= int(v) <= 9 for v in y) and y == [f(x, z) for x, z in zip(a10, b10)]
        except Exception: ok10 = False
    res["входы длиной 8–10 цифр: ответы в 0…9, детерминированно"] = bool(ok10)
    ch = getattr(m, "choose", None); ok_ch = callable(ch)
    if ok_ch:
        for k in range(50):
            rr = np.random.default_rng(k); nov = list(rr.uniform(-.3, .5, len(C))); chn = list(rr.uniform(.1, .6, len(C)))
            idx = ch(nov, chn); idx2 = ch(list(nov), list(chn))
            ok_ch &= (isinstance(idx, (list, tuple)) and 2 <= len(idx) <= 8 and len(set(idx)) == len(idx)
                      and all(isinstance(i, (int, np.integer)) and 0 <= int(i) < len(C) for i in idx) and list(idx) == list(idx2))
    res["choose: 2–8 различных индексов, детерминированно (50 случайных входов)"] = bool(ok_ch)
    good = (res["ответы в 0…9 у всех"] and res["детерминированы все"] and res["choose: 2–8 различных индексов, детерминированно (50 случайных входов)"]
            and res["кандидатов, совпавших с задачей кодов 0–50 на выборке"] == 0 and res["кандидатов-дублей между собой"] == 0 and res["постоянных кандидатов (один ответ)"] == 0
            and res[f"почти-дублей задач кодов 0–50 (κ ≥ {NEAR})"] == 0 and res[f"почти-дублей между кандидатами (κ ≥ {NEAR})"] == 0
            and res[f"кандидатов — почти функция задачи кодов 0–50 (предсказуемость ≥ {PRED}, выше угадывания на {PRED_OVER})"] == 0
            and res[f"кандидатов — почти функция другого кандидата (предсказуемость ≥ {PRED}, выше угадывания на {PRED_OVER})"] == 0
            and res[f"почти постоянных кандидатов (частый ответ ≥ {CONST})"] == 0
            and (res["входы длиной 8–10 цифр: ответы в 0…9, детерминированно"] or not len10))
    return res, bool(good)


if __name__ == "__main__":
    res, good = check(sys.argv[1], len10="--len10" in sys.argv[2:])
    for k, v in res.items(): print(f"{k}: {('да' if v else 'нет') if isinstance(v, bool) else v}")
    print("ИТОГ:", "файл годен" if good else "ФАЙЛ НЕ ГОДЕН"); sys.exit(0 if good else 1)
