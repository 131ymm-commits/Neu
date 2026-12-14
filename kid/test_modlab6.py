"""MODLAB-6: проверка правил выбора снимка на синтетике с известным ответом (положительные контроли до прогона).
python3 kid/test_modlab6.py — падает, если хоть одно правило выбирает не тот снимок."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import modlab as M

M.set_regime(13)


def snap(step, inn, pa, pn, meas):
    return {"step": step, "in": [inn] * 13, "probe_acc": pa, "probe_nll": [pn] * 3, "meas": meas}


def run(snaps):
    return {"steps": snaps[-1]["step"], "snaps": snaps, "final": {f"acc{L}": v for L, v in zip(M.MEAS, snaps[-1]["meas"])}}


# снимок 0 не кандидат (длины обучения 0,5); 1–4 кандидаты
S = [snap(1000, .5, [1, 1, 1], .001, [1.] * 12),        # лучший по всем меркам, но не кандидат: правила не должны его брать
     snap(2000, 1., [1, 1, 1], .1, [1.] * 12),           # решён; первый из равных по точности зонда
     snap(3000, 1., [1, 1, 1], .01, [.95] * 12),         # решён; наименьший NLL зонда среди кандидатов
     snap(4000, 1., [1, 1, .5], .5, [.5] * 12),          # не решён; зонд это видит
     snap(5000, 1., [1, 1, 1], .2, [1.] * 6 + [0.] * 6)]  # итог: зонд 1,0, мера проваливается — «выучен и потерян»
o = M.select(run(S))
assert o["final"]["step"] == 5000 and o["final"]["solved"] == 0.
assert o["probe_acc"]["step"] == 5000, o["probe_acc"]       # равные → поздний: тот же итог
assert o["probe_first"]["step"] == 2000 and o["probe_first"]["solved"] == 1.
assert o["probe_nll"]["step"] == 3000 and o["probe_nll"]["solved"] == 1.
assert o["rand"]["n_cand"] == 4 and o["rand"]["solved"] == .5 and abs(o["rand"]["mean"] - (1 + .95 + .5 + .5) / 4) < 1e-12
assert o["oracle"]["solved"] == 1. and o["oracle"]["mean"] == 1.
assert abs(o["final"]["gap"] - (1 - .5)) < 1e-12              # обещание зонда 1,0, мера 0,5
assert abs(o["probe_nll"]["gap"] - (1 - .95)) < 1e-12

# без кандидатов все правила = итог, rand и oracle — по итогу
S2 = [snap(1000, .5, [1, 1, 1], .1, [1.] * 12), snap(2000, .9, [1, 1, 1], .2, [0.] * 12)]
o2 = M.select(run(S2))
assert all(o2[k]["step"] == 2000 for k in ("final", "probe_acc", "probe_first", "probe_nll"))
assert o2["rand"]["n_cand"] == 0 and o2["rand"]["solved"] == 0. and o2["oracle"]["mean"] == 0.

# порог «решено» — каждая длина 17–28 ≥ 0,9: одна длина 0,89 — не решён
S3 = [snap(1000, 1., [1, 1, 1], .1, [1.] * 11 + [.89]), snap(2000, 1., [1, 1, 1], .1, [.9] * 12)]
o3 = M.select(run(S3))
assert o3["probe_nll"]["step"] == 2000 and o3["final"]["solved"] == 1. and o3["rand"]["solved"] == .5

# итог должен совпадать с последним снимком, иначе — ошибка
bad = run(S); bad["final"]["acc17"] = .123
try:
    M.select(bad); raise SystemExit("не поймано расхождение итога и последнего снимка")
except AssertionError:
    pass
print("правила выбора снимка: все положительные контроли прошли")
