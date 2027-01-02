"""REG32-01 р3, проверяющий: второй заход — мои мутанты против моего патча р3 (test_reg32_r3.py, test_reg32_read_r3.py,
test_make_pilot_r3.py) в местах, которые патч должен держать, и рядом с ними. Одна механическая правка; old входит в файл ровно один раз.
python3 run_mut_r3b.py <вывод.json> [--extra …] — тот же раннер, что run_mut_r3.py, с этим списком."""
R32 = "kid/reg32.py"; RR = "kid/reg32_read.py"; MP = "experiments/2026-12-16_REG32-01/jobs/make_pilot.py"
M = []
def m(i, f, old, new, note): M.append(dict(id=i, file=f, old=old, new=new, note=note))
CV = 'curve.append({"step": it, **{f"acc{L}": acc(net, pad(arm, TS[L][0]), TS[L][1]) for L in CURVE}})'
m("S01", R32, CV, 'curve.append({"step": it, **{f"acc{L}": acc(net, pad(arm, pad(arm, TS[L][0])) if arm in MARK else pad(arm, TS[L][0]), TS[L][1]) for L in CURVE}})',
  "кривая endmark с флагом 0,64")
m("S02", R32, CV, 'curve.append({"step": it, **{f"acc{L}": acc(net, pad(arm, TS[L][0]) if L == 7 else TS[L][0], TS[L][1]) for L in CURVE}})',
  "кривая: вход своей ветви только на длине 7 (5 и 10 — без пустого шага и флага)")
m("S03", R32, "CS = {L: conf_self(net, pad(arm, TS[L][0]), TS[L][1]) for L in LENS}", "CS = {L: conf_self(net, pad(arm, TS[L][0]) if L < 10 else TS[L][0], TS[L][1]) for L in LENS}",
  "уверенность на длинах 10 и 13 — без пустого шага и флага")
m("S04", R32, "T, a, b = numbers(rng, B); X = pad(arm, encode(a, b, T)); Y = truth(a, b)",
  'T, a, b = numbers(rng, B); X = encode(a, b, T) if arm == "thinkpre" and it % 2 == 0 else pad(arm, encode(a, b, T)); Y = truth(a, b)',
  "обучение thinkpre: пустой шаг только на нечётных шагах")
m("S05", R32, 'i = X.shape[0] - 1 - (THINK if PAUSE.get(arm) == "post" else 0)', 'i = X.shape[0] - 1 - (THINK if PAUSE.get(arm) else 0)',
  "пробник h_{T−1} у thinkpre — на шаг раньше (как у think)")
m("S06", RR, "split = (qa[1] > 0 and qc[2] < 0) or (qa[2] < 0 and qc[1] > 0)", "split = (qa[0] > 0 and qc[0] < 0) or (qa[0] < 0 and qc[0] > 0)",
  "λ: «расходятся» — по точкам М2, а не по интервалам (как до р2)")
m("S07", RR, '"reg": "base", "regshuf": "base", "regb": "base"', '"reg": "base", "regshuf": "base", "regb": "reg"', "опора regb — reg")
m("S08", RR, 'out["rows"] = [1]; out["faster"] = [x for x, y in OPP.items() if faster(S, x, y)]',
  'out["rows"] = [1]; out["faster"] = [x for x, y in OPP.items() if faster(S, x, y) and x in JOB["A"]]', "строка 1: «ускоряют» — только ветви задания A")
m("S09", RR, 'out["rows"] = [1]; out["faster"] = [x for x, y in OPP.items() if faster(S, x, y)]',
  'out["rows"] = [1]; out["faster"] = [x for x, y in OPP.items() if faster(S, x, y) or faster(S, y, x)]', "строка 1: «ускоряют» — и когда опора быстрее")
m("S10", MP, 'python3 kid/reg32_read.py "$OUT/pilot_sum.json" {dirs} --mseed {mseed} | tee', 'set +o pipefail; python3 kid/reg32_read.py "$OUT/pilot_sum.json" {dirs} --mseed {mseed} | tee',
  "сводка: pipefail снят перед сводкой")
m("S11", MP, 'python3 kid/reg32_read.py "$OUT/pilot_sum.json" {dirs} --mseed {mseed} | tee', 'python3 kid/reg32_read.py "$OUT/pilot_sum.json" {dirs} --mseed {mseed} 2>/dev/null | tee',
  "сводка: stderr сводки выброшен (код тот же — ожидаю эквивалент по коду, хуже по следу)")
