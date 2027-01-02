"""REG32-01 р3, проверяющий: патч к проверкам kid/reg32.py — то, чего не видят --selftest, kid/test_reg32_r1.py и kid/test_reg32_r2.py
после правок р2 (флаг конца — добавка 0,32).
python3 test_reg32_r3.py [<корень с kid/>]     (≈ 5 с; H 12, 40 шагов, сид 3 — проверка кода, не обучение)
Приём — шпион на входе сети: у каждой из 12 ветвей каждый прямой проход (обучение, кривая, итог, уверенность, пробники h_T и h_{T−1},
точность голов) получает вход формы своей ветви. Форма — по README §3, а не по коду pad():
  ветви без пустого шага и флага — T шагов, на каждом шаге ровно одна единица среди 10 входов a и одна среди 10 входов b, прочее 0;
  think — то же и после числа один пустой шаг (нулевой вход); thinkpre — тот же пустой шаг перед числом;
  endmark — T шагов; у последнего шага ко всем 20 входам прибавлено 0,32 («к последнему входу прибавлено 0,32 по всем 20 каналам»);
  тип входа — float32, как у вход base (encode).
README §3: «Мерные наборы и пробники у think и thinkpre идут с тем же пустым шагом, у endmark — с тем же маркером, что при обучении».
Второй способ для кривой: при 40 шагах точка кривой есть на шаге 40, после неё сеть не меняется, мерные наборы те же — значит
последняя точка кривой равна итогу на длинах 5, 7, 10 у каждой ветви.
Убивает мои живые мутанты р3: E15 (кривая endmark без флага), E16 (кривая thinkpre без пустого шага), E20 (обучение endmark с флагом 0,64)."""
import os, sys, tempfile
import numpy as np
ROOT = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "kid"))
import reg32
ok = []
def chk(name, cond): ok.append((name, bool(cond)))
ARMS12 = ("base", "reg", "regshuf", "regb", "base2", "think", "thinkpre", "endmark", "base3", "reg1", "regshuf1", "regb1")  # README §3


def plain(X):
    """Шаги цифр: значения 0/1, ровно одна единица среди входов a (0–9) и одна среди входов b (10–19)."""
    return (X.ndim == 3 and X.shape[2] == 20 and bool(np.all((X == 0) | (X == 1)))
            and bool(np.all(X[..., :10].sum(-1) == 1)) and bool(np.all(X[..., 10:].sum(-1) == 1)))


def form_ok(arm, X):
    if X.dtype != np.float32 or X.ndim != 3 or X.shape[0] < 1: return False
    if arm == "think": return X.shape[0] >= 2 and not X[-1].any() and plain(X[:-1])
    if arm == "thinkpre": return X.shape[0] >= 2 and not X[0].any() and plain(X[1:])
    if arm == "endmark":
        last = X[-1].astype(np.float64) - 0.32  # 1,32 и 0,32 во float32 — с ошибкой округления порядка 1e-8
        q = np.round(last)
        return bool(np.all(np.abs(last - q) < 1e-6)) and plain(q[None]) and (X.shape[0] == 1 or plain(X[:-1]))
    return plain(X)


calls = {}; bad = {}
_mk = reg32.make_net
def make_spy(arm, seed, lam):
    net = _mk(arm, seed, lam); f0 = net.fwd
    def fwd(X, _f=f0, _a=arm):
        calls[_a] = calls.get(_a, 0) + 1
        if not form_ok(_a, np.asarray(X)): bad.setdefault(_a, []).append((tuple(np.shape(X)), str(np.asarray(X).dtype), float(np.asarray(X)[-1].max())))
        return _f(X)
    net.fwd = fwd  # атрибут экземпляра: grads, head_acc, acc, conf_self, probe и probe_prev зовут s.fwd / net.fwd
    return net
reg32.make_net = make_spy
out = tempfile.mkdtemp(dir=os.environ.get("TMPDIR")); R = {}
try:
    for arm in ARMS12:
        R[arm] = reg32.run((arm, 3, 40, .3, 12, out, 3240))
finally:
    reg32.make_net = _mk
# прямых проходов на ветвь: 40 шагов обучения + 20 точек кривой × 3 длины + итог 9 длин + уверенность 9 длин + пробники h_T и h_{T−1} (+ головы)
chk("1 шпион видит все проходы: у каждой ветви ≥ 40 + 60 + 9 + 9 + 2 = 120 прямых проходов", all(calls.get(a, 0) >= 120 for a in ARMS12))
chk("2 вход каждой ветви во всех прямых проходах — формы README §3 (обучение, кривая, итог, уверенность, пробники, головы): ветвей с нарушением — 0"
    + (f"; нарушения: { {a: v[:2] for a, v in bad.items()} }" if bad else ""), not bad)
chk("2б в том числе endmark: флаг 0,32 у последней цифры при обучении и во всех мерах (не 0, не 0,64)", "endmark" not in bad and calls.get("endmark", 0) >= 120)
chk("2в в том числе think и thinkpre: пустой шаг после (до) числа при обучении и во всех мерах, кривая тоже", "think" not in bad and "thinkpre" not in bad)
cv = {a: [abs(R[a]["curve"][-1][f"acc{L}"] - R[a]["final"][f"acc{L}"]) for L in (5, 7, 10)] for a in ARMS12}
chk("3 последняя точка кривой (шаг 40) = итог на длинах 5, 7, 10 у всех 12 ветвей (сеть после неё не меняется; мерные наборы те же)",
    all(R[a]["curve"][-1]["step"] == 40 for a in ARMS12) and all(max(v) == 0 for v in cv.values()))
for nm, v in ok: print(("✓ " if v else "✗ ") + nm)
print("ИТОГ: всё прошло" if all(v for _, v in ok) else "ИТОГ: ЕСТЬ ПРОВАЛЫ"); sys.exit(0 if all(v for _, v in ok) else 1)
