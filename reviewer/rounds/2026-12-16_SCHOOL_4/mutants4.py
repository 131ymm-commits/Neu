"""Мутанты SCHOOL р4 (Независимый проверяющий) — на код, изменённый после р3 (34196400..e95ce00a). Написаны до чтения
docs/school/mutants_author/ и последнего пункта README §8.11. До них я видел (часть предмета): строку коммита e95ce00a «мои мутанты: 35,
первый заход — живы 3 (S01, C03, C05)» и в kid/test_school_r3fix.py случаи с пометками «мутант S01» (H3: среднее свежих 0,1833 при лучшей 0,35),
«мутант C03» (H6: верный путь только в закомментированной строке SRC), «мутант C05» (H6: путь с хвостом .old). Мои похожие — R04, C04, C06.
Формат: (id, файл, правки [(было, стало), …], что меняет, опции). «Было» входит в файл коммита предмета ровно один раз (run_mutants4.py --list).
Правка — одна механическая (знак, константа, имя, место вызова). Перенос строки — две замены одной правки (N20).
Опции: order — порядок тестов (ускорение); skip — тесты, которые изменённый файл не читают и не исполняют (довод — grep, findings.md)."""
NO, SR, MD, TP = "kid/noah.py", "kid/school_read.py", "docs/school/jobs/make_day.py", "docs/school/jobs/school_day.sh"
RETRO_CALL = "    if SUBJ: retro_no_reward(meta)  # NOAH: SCHOOL р3 № 1 — награда перехода дня 1 (796 дней) снимается задним числом\n"
SAVE_END = "    K.save(state, nets, meta, mem); shutil.copy(logp, os.path.join(out, \"log.jsonl\"))\n"
UCB_R = 'cur0 = T["cur"]; tot = sum(T["n"])\n        ucb = [(T["r"][j] / T["n"][j] + .3 * np.sqrt(np.log(tot + 1) / T["n"][j])) if T["n"][j] else 9 for j in range(len(T["arms"]))]'
G4F = 'and (fresh is None or (float(np.mean(fresh)) >= GATE2["cur_over_len"] - EPS and min(fresh) >= GATE2["cur_task_over_len"] - EPS)),'
TD = 'task_drop = {k: max(max(ov(pr, f), float(left_tasks[str(k)][i])) - ov(pb, f) for i, f in enumerate(SUBJ_CODES[k]))'
G4P = 'all(gb[f"subj{k}"]["over_len"] >= floor[k] - EPS for k in floor) and all(v <= GATE2["prev_subj_task_drop"] + EPS for v in task_drop.values())}'
LT = 'if pp: left_tasks[str(psw["subject"])] = [pp[f]["acc47"] - pp[f]["guess47_len"] for f in SUBJ_CODES[psw["subject"]]]'
THR = 'thr = SWITCH["stall_delta"] * (life_days / SCHOOL_DAY if life_days else 1.); stall = d < thr - EPS'
ASSERT = 'assert life_days is None or life_days == len(log), ("дни жизни задания и строки журнала расходятся", life_days, len(log))'
SRC_RE = 'src = re.findall(r"^const SRC=\'([^\'\\n]*)\';", open(PAGE, encoding="utf-8").read(), re.M)'
SRC_CHK = 'len(L) >= 2 and len(src) == 1 and src[0].endswith("/" + L[1]),'
V2CHK = 'not os.path.exists(v2job) or os.path.exists(v2),'
RM = 'rm -rf "$ST" "$OUT/log.jsonl" "$OUT/log.jsonl.gz"; mkdir -p "$ST"; cp "$PREV/state.npz" "$PREV/meta.json" "$ST/"'
LOOP3 = '"kid/test_school_r3.py --all" "kid/test_school_retry_r3.py" "kid/test_school_r3fix.py --all"; do'
SRCALL = 'python3 kid/school_read.py "$PREV" "$ST" "$OUT/log.jsonl" --ref "$REF" --prev "$PREVSUM" --days "$n" --json "$OUT/summary.json"'
# шаблон и генератор: test_noah, r1, r2, boundary_r2 их не читают и не исполняют (grep по четырём файлам: 0 ссылок на school_day.sh, make_day.py)
TC = {"order": ["x3", "r3", "rt", "fx", "md"], "skip": ["a", "r1", "r2", "b2"]}
M = [
    # ---- noah.py: снятие награды задним числом (SCHOOL р3 № 1) и его вызов ----
    ("N01", NO, [(RETRO_CALL, RETRO_CALL.replace("if SUBJ:", "if False:"))], "снятия нет: вызов выключен", {}),
    ("N02", NO, [(RETRO_CALL, RETRO_CALL.replace("if SUBJ:", "if True:"))], "снятие и без школы (без NOAH_SUBJ)", {}),
    ("N03", NO, [(RETRO_CALL, RETRO_CALL.replace("if SUBJ:", "if SUBJ == 1:"))], "снятие только при одном предмете: с предмета 2 награда дня 1 остаётся", {}),
    ("N04", NO, [('h["stage"] + 1 >= subjects.first_code(1)', 'h["stage"] >= subjects.first_code(1)')], "ступень 28 не в счёт: переход дня 1 не снимается", {}),
    ("N05", NO, [('h["stage"] + 1 >= subjects.first_code(1)', 'h["stage"] + 1 >= subjects.first_code(SUBJ)')], "граница ступени от текущего предмета: с предмета 2 — только ступени ≥ 34", {}),
    ("N06", NO, [('if h["stage"] + 1 >= subjects.first_code(1) and h["days"]', 'if h["days"]')], "без условия ступени: снимается и переход kid6 23 → 24 (4708 дней)", {}),
    ("N07", NO, [('h["days"] > K.MAXSTAGE and not h.get', 'h["days"] >= K.MAXSTAGE and not h.get')], "срок 15 — тоже «дольше срока»: снимаются переходы 31 и 32 (по 15 дней)", {}),
    ("N08", NO, [('h["days"] > K.MAXSTAGE and not h.get', 'h["days"] > K.MAXSTAGE + 1 and not h.get')], "ослабление: 16 дней не снимаются", {}),
    ("N09", NO, [(' and not h.get("no_reward"):\n            j = T', ':\n            j = T')], "без стража no_reward: повторный вызов и записи правила № 10 снимаются ещё раз", {}),
    ("N10", NO, [('T["n"][j] -= 1; T["r"][j]', 'T["n"][j] -= 0; T["r"][j]')], "n не уменьшается", {}),
    ("N11", NO, [('T["r"][j] -= 1 / h["days"]', 'T["r"][j] -= 1 / K.MAXSTAGE')], "снимается 1/15, а не 1/дни", {}),
    ("N12", NO, [('T["r"][j] -= 1 / h["days"]', 'T["r"][j] -= 0.')], "r не уменьшается", {}),
    ("N13", NO, [('j = T["arms"].index(h["arm"]); T["n"][j] -= 1', 'j = T["cur"]; T["n"][j] -= 1')], "снимается с текущего рычага, а не с рычага перехода", {}),
    ("N14", NO, [('h["no_reward"] = True; h["retro"] = "SCHOOL р3 № 1"', 'h["retro"] = "SCHOOL р3 № 1"')], "запись не помечена no_reward: повтор снимает ещё раз", {}),
    ("N15", NO, [("    if fixed:\n        cur0", "    if not fixed:\n        cur0")], "рычаг не пересчитывается после снятия", {}),
    ("N16", NO, [(UCB_R, UCB_R.replace("+ .3 *", "+ .2 *"))], "UCB снятия: коэффициент 0,2 (у перехода — 0,3)", {}),
    ("N17", NO, [(UCB_R, UCB_R.replace("np.log(tot + 1)", "np.log(tot)"))], "UCB снятия: log(tot) вместо log(tot + 1)", {}),
    ("N18", NO, [(UCB_R, UCB_R.replace("else 9 for j", "else 0 for j"))], "UCB снятия: неопробованный рычаг — 0", {}),
    ("N19", NO, [('T["cur"] = int(np.argmax(ucb))\n        T.setdefault', 'T["cur"] = int(np.argmin(ucb))\n        T.setdefault')], "рычаг — argmin", {}),
    ("N20", NO, [(RETRO_CALL, ""), (SAVE_END, "    if SUBJ: retro_no_reward(meta)\n" + SAVE_END)],
     "место вызова: снятие в конце прогона — первый учебный день после правки ещё идёт на рычаге 0,6", {}),
    ("N21", NO, [('h["no_reward"] = True; h["retro"] = "SCHOOL р3 № 1"; fixed.append(dict(h))', 'fixed.append(dict(h)); h["no_reward"] = True; h["retro"] = "SCHOOL р3 № 1"')],
     "в записи retro.fixed — копия до пометок (описательно)", {}),
    ("N22", NO, [('T.setdefault("retro", []).append({"day": meta["day"],', 'T.setdefault("retro", []).append({"day": meta["day"] + 1,')], "день в записи retro (описательно)", {}),
    ("N23", NO, [('"cur_before": cur0,', '"cur_before": T["cur"],')], "cur_before — уже новый рычаг (описательно)", {}),
    # ---- school_read.py: Г4 и на свежих наборах (№ 8) ----
    ("R01", SR, [('fresh = fr["over_len"] if fr and cur is not None and fr.get("codes") == SUBJ_CODES[cur] else None', 'fresh = fr["over_len"] if fr and cur is not None else None')], "свежие наборы чужих кодов в счёт", {}),
    ("R02", SR, [(G4F, G4F.replace("(fresh is None or (", "(fresh is not None and ("))], "без свежих наборов Г4 не пройден", {}),
    ("R03", SR, [(G4F, G4F.replace("float(np.mean(fresh))", "float(np.median(fresh))"))], "свежие: медиана вместо среднего", {}),
    ("R04", SR, [(G4F, G4F.replace("float(np.mean(fresh))", "float(max(fresh))"))], "свежие: лучшая задача вместо среднего", {}),
    ("R05", SR, [(G4F, G4F.replace("float(np.mean(fresh))", "float(min(fresh))"))], "свежие: худшая задача ≥ 0,2 (строже)", {}),
    ("R06", SR, [(G4F, G4F.replace('min(fresh) >= GATE2["cur_task_over_len"]', 'min(fresh) >= GATE2["cur_over_len"]'))], "свежие: худшая против 0,2, а не 0,05", {}),
    ("R07", SR, [(G4F, G4F.replace("min(fresh) >=", "min(fresh[1:]) >="))], "свежие: худшая без первой задачи", {}),
    ("R08", SR, [(G4F, G4F.replace('float(np.mean(fresh)) >= GATE2["cur_over_len"] - EPS', 'float(np.mean(fresh)) >= GATE2["cur_over_len"]'))], "свежие: среднее без допуска", {}),
    ("R09", SR, [(G4F, G4F.replace('min(fresh) >= GATE2["cur_task_over_len"] - EPS', 'min(fresh) >= GATE2["cur_task_over_len"]'))], "свежие: худшая без допуска", {}),
    ("R10", SR, [('fr = b.get("kid_fresh"); fresh =', 'fr = r.get("kid_fresh"); fresh =')], "свежие — опоры, а не конца дня", {}),
    ("R11", SR, [(G4F, G4F.replace("- EPS and min(fresh)", "- EPS or min(fresh)"))], "свежие: среднее или худшая", {}),
    ("R12", SR, [('{"mean": float(np.mean(fresh)), "min": float(min(fresh))}', '{"mean": float(np.mean(fresh)), "min": float(max(fresh))}')], "поле fresh_over_len.min — максимум (описательно)", {}),
    # ---- Г4п по худшей задаче (№ 7) и уровни задач в день ухода ----
    ("R13", SR, [(TD, TD.replace("max(max(ov(pr, f), float(left_tasks[str(k)][i])) - ov(pb, f)", "max(float(left_tasks[str(k)][i]) - ov(pb, f)"))], "уровень задачи — только уход (без опоры)", {}),
    ("R14", SR, [(TD, TD.replace("max(max(ov(pr, f), float(left_tasks[str(k)][i])) - ov(pb, f)", "max(ov(pr, f) - ov(pb, f)"))], "уровень задачи — только опора (без ухода)", {}),
    ("R15", SR, [(TD, TD.replace("{k: max(max(", "{k: min(max("))], "лучшая задача вместо худшей", {}),
    ("R16", SR, [(TD, TD.replace("max(max(ov(pr, f),", "max(min(ov(pr, f),"))], "min(опора, уход) вместо max", {}),
    ("R17", SR, [(TD, TD.replace("left_tasks[str(k)][i]", "left_tasks[str(k)][0]"))], "уровень ухода первой задачи для всех", {}),
    ("R18", SR, [(G4P, G4P.replace("and all(v <=", "and any(v <="))], "any вместо all по прежним предметам", {}),
    ("R19", SR, [(G4P, G4P.replace('v <= GATE2["prev_subj_task_drop"] + EPS', 'v <= GATE2["prev_subj_task_drop"]'))], "Г4п по задаче без допуска", {}),
    ("R20", SR, [('"prev_subj_task_drop": .1}', '"prev_subj_task_drop": .2}')], "порог задачи 0,2", {}),
    ("R21", SR, [(G4P, G4P.replace("for k in floor) and all(v", "for k in floor) or all(v"))], "Г4п: среднее или задачи", {}),
    ("R22", SR, [('ov = lambda p, f: p[f]["acc47"] - p[f]["guess47_len"]', 'ov = lambda p, f: p[f]["acc47"] - p[f]["guess47"]')], "Г4п по задаче — над слитым угадыванием", {}),
    ("R23", SR, [('pp = prev["end"]["kid"].get("per")', 'pp = prev["end"]["twin"].get("per")')], "уровни задач ухода — близнеца", {}),
    ("R24", SR, [(LT, LT.replace('pp[f]["acc47"] - pp[f]["guess47_len"]', 'pp[f]["acc47"] - pp[f]["guess47"]'))], "уровни задач ухода — над слитым угадыванием", {}),
    ("R25", SR, [(LT, LT.replace("if pp: left_tasks", "if not pp: left_tasks"))], "уровни задач ухода не пишутся", {}),
    ("R26", SR, [('left_tasks = dict((prev or {}).get("subjects_left_tasks") or {})', 'left_tasks = {}')], "уровни задач не переносятся", {}),
    ("R27", SR, [('"gate_phone": gate_phone(r, b, left, left_tasks)', '"gate_phone": gate_phone(r, b, left)')], "уровни задач не доходят до ворот", {}),
    ("R28", SR, [(LT, LT.replace('for f in SUBJ_CODES[psw["subject"]]]', 'for f in SUBJ_CODES[max(SUBJ_CODES)]]'))], "уровни задач — по кодам текущего предмета", {}),
    ("R29", SR, [('"subjects_left_tasks": left_tasks,', '"subjects_left_tasks": left,')], "в сводку пишется не то поле", {}),
    ("R30", SR, [(LT, LT.replace('left_tasks[str(psw["subject"])]', 'left_tasks[str(max(SUBJ_CODES))]'))], "уровни задач ухода — под ключом текущего предмета", {}),
    # ---- застой на 450 дней жизни (№ 6), --days ----
    ("R31", SR, [(THR, THR.replace("life_days / SCHOOL_DAY", "SCHOOL_DAY / life_days"))], "порог: 450 / n вместо n / 450", {}),
    ("R32", SR, [("SCHOOL_DAY = 450  #", "SCHOOL_DAY = 400  #")], "учебный день 400", {}),
    ("R33", SR, [(THR, THR.replace("if life_days else 1.)", "if life_days is not None else 1.)"))], "0 дней — порог 0 (а не 0,01)", {}),
    ("R34", SR, [(THR, THR.replace("stall = d < thr - EPS", 'stall = d < SWITCH["stall_delta"] - EPS'))], "порог посчитан, но не применён", {}),
    ("R35", SR, [(THR, THR.replace("stall = d < thr - EPS", "stall = d <= thr - EPS"))], "застой: ≤ вместо <", {}),
    ("R36", SR, [(THR, THR.replace("stall = d < thr - EPS", "stall = d < thr + EPS"))], "застой: допуск в другую сторону", {}),
    ("R37", SR, [(ASSERT, ASSERT.replace("life_days == len(log)", "life_days >= len(log)"))], "сверка дней: ≥ вместо ==", {}),
    ("R38", SR, [(ASSERT, ASSERT.replace("assert life_days is None or", "assert True or"))], "сверки дней нет", {}),
    ("R39", SR, [("life_days=int(dd) if dd else None)", "life_days=None)")], "--days из командной строки не доходит", {}),
    ("R40", SR, [('"switch": switch(a, b, prev, life_days)', '"switch": switch(a, b, prev)')], "дни не доходят до правила застоя", {}),
    ("R41", SR, [('"life_days": life_days, "stall_threshold": thr}', '"life_days": life_days, "stall_threshold": SWITCH["stall_delta"]}')], "поле порога — 0,01 (описательно)", {}),
    ("R42", SR, [(THR, THR.replace("(life_days / SCHOOL_DAY if life_days else 1.)", "(min(life_days, SCHOOL_DAY) / SCHOOL_DAY if life_days else 1.)"))], "порог не выше 0,01 (дни > 450 — как 450)", {}),
    ("R43", SR, [('dd = arg("--days")', 'dd = arg("--day")')], "ключ --days не читается", {}),
    # ---- last_stage_total (№ 12) ----
    ("R44", SR, [('"unlock_day": b["day"] - b["sd"],', '"unlock_day": b["day"] - b["sd"] + 1,')], "unlock_day = first_day", {}),
    ("R45", SR, [('"first_day": b["day"] - b["sd"] + 1,', '"first_day": b["day"] - b["sd"],')], "first_day = unlock_day", {}),
    # ---- make_day.py --chain: пересчёт без сводки (№ 10), страница (№ 11) ----
    ("C01", MD, [(V2CHK, "True,")], "проверки пересчёта нет", TC),
    ("C02", MD, [('v2job = f"gha_par/school_d{n - 1:02d}_v2.sh"', 'v2job = f"gha_par/school_d{n:02d}_v2.sh"')], "задание пересчёта — сегодняшнего дня", TC),
    ("C03", MD, [(V2CHK, "not os.path.exists(v2job) or os.path.exists(want),")], "сводка пересчёта — любая из двух", TC),
    ("C04", MD, [(SRC_RE, SRC_RE.replace("r\"^const SRC=", "r\"const SRC="))], "SRC без привязки к началу строки (комментарий в счёт)", TC),
    ("C05", MD, [(SRC_CHK, SRC_CHK.replace("len(src) == 1", "len(src) >= 1"))], "строк SRC — хотя бы одна", TC),
    ("C06", MD, [(SRC_CHK, SRC_CHK.replace('src[0].endswith("/" + L[1])', '("/" + L[1]) in src[0]'))], "путь — подстрока SRC", TC),
    ("C07", MD, [(SRC_CHK, SRC_CHK.replace('src[0].endswith("/" + L[1])', 'src[0].endswith(L[1])'))], "путь — окончание без «/»", TC),
    ("C08", MD, [(SRC_RE, SRC_RE.replace(", re.M)", ")"))], "без re.M: SRC ищется только в первой строке файла", TC),
    ("C09", MD, [(SRC_CHK, SRC_CHK.replace('src[0].endswith("/" + L[1])', 'src[0].endswith("/" + L[0])'))], "SRC сверяется со строкой состояния, а не выгрузки", TC),
    # ---- school_day.sh: повтор дня (№ 5), --days (№ 6), три новые самопроверки ----
    ("T01", TP, [(RM, RM.replace(' "$OUT/log.jsonl.gz";', ";"))], "повтор: сжатый журнал прошлого прогона остаётся", TC),
    ("T02", TP, [(RM, RM.replace('rm -rf "$ST" "$OUT/log.jsonl"', 'rm -rf "$OUT/log.jsonl"'))], "повтор: состояние с журналом прошлого прогона остаётся", TC),
    ("T03", TP, [(RM, RM.replace('rm -rf "$ST" "$OUT/log.jsonl" ', 'rm -rf "$ST" '))], "повтор: $OUT/log.jsonl не чистится (noah.py его перезаписывает)", TC),
    ("T04", TP, [(SRCALL, SRCALL.replace('--days "$n"', "--days 450"))], "--days 450 при любой длине дня", TC),
    ("T05", TP, [(SRCALL, SRCALL.replace(' --days "$n"', ""))], "сводка без --days", TC),
    ("T06", TP, [(LOOP3, LOOP3.replace(' "kid/test_school_r3fix.py --all"', ""))], "самопроверка r3fix выпала из цикла", TC),
    ("T07", TP, [(LOOP3, LOOP3.replace(' "kid/test_school_retry_r3.py"', ""))], "самопроверка повтора выпала из цикла", TC),
    ("T08", TP, [(RM, 'mkdir -p "$ST"; cp "$PREV/state.npz" "$PREV/meta.json" "$ST/"; rm -rf "$ST/log.jsonl" "$OUT/log.jsonl" "$OUT/log.jsonl.gz"')],
     "чистка после копии и только журнала в $ST (по поведению — то же)", TC),
    ("T09", TP, [(RM, RM.replace('rm -rf "$ST" ', 'rm -rf "$ST/log.jsonl" '))], "чистится только журнал в $ST (по поведению — то же)", TC),
]
