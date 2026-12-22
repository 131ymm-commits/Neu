"""Проверяющий, LADDER-01 р5, вторая волна: мутанты того же нового кода kid/ladder_read.py против самопроверки автора и моего патча
test_read_r5.py (урок: вторая волна — против своего патча). Формат — как mutants_r5.py: (ID, было, стало, вид)."""
M = [
 ("W01", "t = float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))))", "t = float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x) - 1)))", "p_upper: √(n − 1) в t"),
 ("W02", "t = float(x.mean() / (x.std(ddof=1) /", "t = float(x.mean() / (x.std(ddof=0) /", "p_upper: ddof 0 в t"),
 ("W03", "if abs(1 - c * d) < 1e-15: break", "if abs(1 - c * d) < 1e-10: break", "допуск цепной дроби 1e-10"),
 ("W04", "if len(x) < 2: return float(\"nan\")", "if len(x) < 3: return float(\"nan\")", "p_upper: n = 2 — NaN"),
 ("W05", "if not x.std(ddof=1) > 0: return 0. if x.mean() > 0 else 1.", "if not x.std(ddof=1) > 0: return 0. if x.mean() >= 0 else 1.", "постоянный нулевой контраст — p 0"),
 ("W06", "if x > (a + 1) / (a + b + 2): return 1 - _betainc(b, a, 1 - x)", "if x > (a + 1) / (a + b + 2): return 1 - _betainc(a, b, 1 - x)", "дополнение без перестановки a, b"),
 ("W07", "\"gates_failed\": gb3.get(\"failed\", []), \"hyp\": hyp}", "\"gates_failed\": gb3.get(\"failed\", [])[:1], \"hyp\": hyp}", "json: только первый провал"),
 ("W08", "blocked = gb3[\"applied\"] and bool(gb3[\"failed\"])", "blocked = gb3[\"applied\"] and len(gb3[\"failed\"]) > 1", "блок при двух провалах"),
 ("W09", "g = {\"applied\": bool(has0 and hask), \"eps\": eps, \"rho\": rho}", "g = {\"applied\": bool(has0 and hask), \"eps\": rho, \"rho\": eps}", "json: ε и ρ местами"),
 ("W10", "g[\"null\"] = {\"ci90\": paired_t(x0, .95)", "g[\"null\"] = {\"ci90\": paired_t(x0 + eps, .95)", "json: интервал нуля со сдвигом ε"),
 ("W11", "if x <= 0 or x >= 1: return float(x >= 1)", "if x <= 0 or x >= 1: return float(x > 1)", "I_1 = 0"),
 ("W12", "h = tq(p, n - 1) * float(d.std(ddof=1)) / math.sqrt(n); return [m, m - h, m + h]", "h = tq(p, n - 1) * float(d.std(ddof=1)) / math.sqrt(n); return [m, m - h, m + 2 * h]", "ci_raw: верхняя граница — две полуширины"),
]
