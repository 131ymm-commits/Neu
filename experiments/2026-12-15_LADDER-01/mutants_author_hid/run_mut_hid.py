"""Мои мутанты проверки области 4 после находки A арбитра 4 (16.12.2026; ворота 5): правило перемаркировки и почти постоянного
в kid/ladder_hidden_check.py. Каждый — одна механическая правка; убит, если kid/test_ladder_hidden_check.py проваливается.
python3 run_mut_hid.py <корень репозитория> <рабочая папка> — снимок kid/ делается один раз в начале."""
import os, shutil, subprocess, sys
ROOT, WORK = sys.argv[1], sys.argv[2]; F = "ladder_hidden_check.py"
M = [
 ("H01 порог предсказуемости 0,99", "PRED, PRED_OVER, CONST = .95, .05, .95", "PRED, PRED_OVER, CONST = .99, .05, .95"),
 ("H02 без запаса над угадыванием", "PRED, PRED_OVER, CONST = .95, .05, .95", "PRED, PRED_OVER, CONST = .95, 0., .95"),
 ("H03 почти постоянный — от 0,99", "PRED, PRED_OVER, CONST = .95, .05, .95", "PRED, PRED_OVER, CONST = .95, .05, .99"),
 ("H04 направление перевёрнуто (уточнение ловится)", "sum(any(relabel(k, o) for k in known) for o in outs)", "sum(any(relabel(o, k) for k in known) for o in outs)"),
 ("H05 кандидат — функция самого себя", "any(relabel(outs[j], outs[i]) for j in range(len(outs)) if j != i)", "any(relabel(outs[j], outs[i]) for j in range(len(outs)))"),
 ("H06 почти постоянный по точности, а не по доле", "sum(predictability(o, o)[1] >= CONST for o in outs)", "sum(predictability(o, o)[0] >= CONST for o in outs)"),
 ("H07 перемаркировка задач не в итоге", "== 0\n            and res[f\"кандидатов — почти функция другого кандидата", "< 99\n            and res[f\"кандидатов — почти функция другого кандидата"),
 ("H08 перемаркировка кандидатов не в итоге", "(предсказуемость ≥ {PRED}, выше угадывания на {PRED_OVER})\"] == 0\n            and res[f\"почти постоянных", "(предсказуемость ≥ {PRED}, выше угадывания на {PRED_OVER})\"] < 99\n            and res[f\"почти постоянных"),
 ("H09 почти постоянный не в итоге", "and res[f\"почти постоянных кандидатов (частый ответ ≥ {CONST})\"] == 0", "and res[f\"почти постоянных кандидатов (частый ответ ≥ {CONST})\"] < 99"),
 ("H10 лучшее отображение по столбцам", "return float(cnt.max(1).sum() / len(y))", "return float(cnt.max(0).sum() / len(y))"),
 ("H11 угадывание — по x", "float(cnt.sum(0).max() / len(y))", "float(cnt.sum(1).max() / len(y))"),
 ("H12 порог «выше угадывания» нестрогий в другую сторону", "return p >= PRED and p > g + PRED_OVER", "return p >= PRED and p >= g - PRED_OVER"),
 ("H13 предсказуемость строго больше порога", "return p >= PRED and p > g + PRED_OVER", "return p > PRED + .04 and p > g + PRED_OVER"),
 ("H14 только задачи кодов 0–49", "sum(any(relabel(k, o) for k in known) for o in outs)", "sum(any(relabel(k, o) for k in known[:50]) for o in outs)"),
]
src0 = os.path.join(ROOT, "kid"); base = os.path.join(WORK, "kid0"); shutil.rmtree(base, ignore_errors=True); shutil.copytree(src0, base, ignore=shutil.ignore_patterns("__pycache__"))
alive = 0; env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", OMP_NUM_THREADS="1")
for name, a, b in M:
    d = os.path.join(WORK, "kidm"); shutil.rmtree(d, ignore_errors=True); shutil.copytree(base, d)
    s = open(os.path.join(d, F)).read(); assert s.count(a) == 1, (name, s.count(a)); open(os.path.join(d, F), "w").write(s.replace(a, b))
    r = subprocess.run([sys.executable, os.path.join(d, "test_ladder_hidden_check.py")], capture_output=True, text=True, env=env, timeout=600)
    killed = r.returncode != 0; alive += not killed
    why = [l for l in r.stdout.splitlines() if l.startswith("ПРОВАЛ")][:1] or [r.stderr.strip().splitlines()[-1] if r.stderr.strip() else ""]
    print(("убит " if killed else "ЖИВ  ") + name + ("  (" + why[0][:140] + ")" if killed else ""), flush=True)
print(f"живых {alive} из {len(M)}")
