"""Мои мутанты правок по SCHOOL р3 (ворота 5): одна механическая правка верной реализации на мутанта.
Прогон — в копии дерева (kid/, docs/school/, apps/phone/; gha_out и gha_par — ссылками, только чтение): сначала моя
kid/test_school_r3fix.py (до первого провала), для выживших — остальные восемь самопроверок задания дня, как в шаблоне.
Убит — провал хотя бы одной. Запуск из корня: python3 docs/school/mutants_author/run_mut_r3fix.py [имена через запятую]"""
import os, shutil, subprocess, sys, tempfile, time
ROOT = os.getcwd()
M = [  # (имя, файл, было, стало, что меняет)
 ("B01", "kid/noah.py", 'if h["stage"] + 1 >= subjects.first_code(1) and', 'if h["stage"] >= subjects.first_code(1) and', "переход 28 → 29 не считается школьным"),
 ("B02", "kid/noah.py", 'and h["days"] > K.MAXSTAGE and not h.get("no_reward"):', 'and h["days"] >= K.MAXSTAGE and not h.get("no_reward"):', "снимаются и ступени ровно 15 дней"),
 ("B03", "kid/noah.py", 'T["n"][j] -= 1; T["r"][j] -= 1 / h["days"]', 'T["n"][j] -= 1; T["r"][j] -= 1 / K.MAXSTAGE', "снимается 1/15 вместо 1/дни"),
 ("B04", "kid/noah.py", '        T["cur"] = int(np.argmax(ucb))\n        T.setdefault("retro"', '        T.setdefault("retro"', "рычаг не пересчитывается"),
 ("B05", "kid/noah.py", 'ucb = [(T["r"][j] / T["n"][j] + .3 * np.sqrt(np.log(tot + 1) / T["n"][j])) if T["n"][j] else 9 for j in range(len(T["arms"]))]\n        T["cur"]',
         'ucb = [(T["r"][j] / T["n"][j] + .03 * np.sqrt(np.log(tot + 1) / T["n"][j])) if T["n"][j] else 9 for j in range(len(T["arms"]))]\n        T["cur"]', "другой вес разведки в пересчёте"),
 ("B06", "kid/noah.py", '    if SUBJ: retro_no_reward(meta)  # NOAH', '    retro_no_reward(meta)  # NOAH', "снятие и без школы"),
 ("B07", "kid/noah.py", '    if SUBJ: retro_no_reward(meta)  # NOAH', '    pass  # NOAH', "снятия нет"),
 ("B08", "kid/noah.py", 'h["no_reward"] = True; h["retro"] = "SCHOOL р3 № 1"', 'h["retro"] = "SCHOOL р3 № 1"', "без пометки no_reward — снимается каждый день заново"),
 ("S01", "kid/school_read.py", 'and (fresh is None or (float(np.mean(fresh)) >=', 'and (fresh is None or (float(max(fresh)) >=', "Г4 на свежих — по лучшей, не по среднему"),
 ("S02", "kid/school_read.py", 'and min(fresh) >= GATE2["cur_task_over_len"] - EPS)),', 'and min(fresh) >= GATE2["cur_task_over_len"] - EPS)) or True,', "Г4 всегда пройден"),
 ("S03", "kid/school_read.py", 'float(np.mean(fresh)) >= GATE2["cur_over_len"] - EPS and', 'float(np.mean(fresh)) >= GATE2["cur_over_len"] and', "без допуска у среднего свежих"),
 ("S04", "kid/school_read.py", 'fresh = fr["over_len"] if fr and cur is not None and fr.get("codes") == SUBJ_CODES[cur] else None', 'fresh = fr["over_len"] if fr and cur is not None else None', "свежие наборы чужих кодов в счёт"),
 ("S05", "kid/school_read.py", 'max(max(ov(pr, f), float(left_tasks[str(k)][i])) - ov(pb, f)', 'max(float(left_tasks[str(k)][i]) - ov(pb, f)', "уровень задачи — без опоры"),
 ("S06", "kid/school_read.py", 'all(v <= GATE2["prev_subj_task_drop"] + EPS for v in task_drop.values())', 'all(v <= GATE2["prev_subj_task_drop"] for v in task_drop.values())', "без допуска у падения задачи"),
 ("S07", "kid/school_read.py", 'all(v <= GATE2["prev_subj_task_drop"] + EPS for v in task_drop.values())', 'all(v <= GATE2["prev_subj_drop"] + EPS for v in task_drop.values())', "порог задачи 0,02 вместо 0,1"),
 ("S08", "kid/school_read.py", 'task_drop = {k: max(max(ov(pr, f)', 'task_drop = {k: min(max(ov(pr, f)', "худшая задача — по наименьшему падению"),
 ("S09", "kid/school_read.py", '    left_tasks = dict((prev or {}).get("subjects_left_tasks") or {})', '    left_tasks = {}', "уровни задач не переносятся"),
 ("S10", "kid/school_read.py", 'for f in SUBJ_CODES[psw["subject"]]]', 'for f in SUBJ_CODES[max(SUBJ_CODES)]]', "уровни задач — по кодам текущего предмета"),
 ("S11", "kid/school_read.py", '(life_days / SCHOOL_DAY if life_days else 1.)', '(SCHOOL_DAY / life_days if life_days else 1.)', "порог обратно пропорционален дням"),
 ("S12", "kid/school_read.py", '"switch": switch(a, b, prev, life_days)', '"switch": switch(a, b, prev)', "сводка не передаёт дни"),
 ("S13", "kid/school_read.py", '    assert life_days is None or life_days == len(log), ("дни жизни задания и строки журнала расходятся", life_days, len(log))\n',
         '', "нет сверки дней со строками журнала"),
 ("S14", "kid/school_read.py", 'life_days=int(dd) if dd else None)', 'life_days=None)', "--days не читается"),
 ("S15", "kid/school_read.py", '"gate_phone": gate_phone(r, b, left, left_tasks)', '"gate_phone": gate_phone(r, b, left)', "ворота без уровней задач"),
 ("S16", "kid/school_read.py", '"unlock_day": b["day"] - b["sd"],', '"unlock_day": b["day"] - b["sd"] + 1,', "день открытия = первый день"),
 ("S17", "kid/school_read.py", 'thr = SWITCH["stall_delta"] * (life_days / SCHOOL_DAY if life_days else 1.); stall = d < thr - EPS',
         'thr = SWITCH["stall_delta"] * (life_days / SCHOOL_DAY if life_days else 1.); stall = d < SWITCH["stall_delta"] - EPS', "порог пишется, а застой — по 0,01"),
 ("C01", "docs/school/jobs/make_day.py", 'not os.path.exists(v2job) or os.path.exists(v2),', 'True,', "задание пересчёта без сводки не ловится"),
 ("C02", "docs/school/jobs/make_day.py", 'v2job = f"gha_par/school_d{n - 1:02d}_v2.sh"', 'v2job = f"gha_par/school_d{n:02d}_v2.sh"', "задание пересчёта — не того дня"),
 ("C03", "docs/school/jobs/make_day.py", '''src = re.findall(r"^const SRC='([^'\\n]*)';", open(PAGE, encoding="utf-8").read(), re.M)''',
         '''src = re.findall(r"const SRC='([^'\\n]*)';", open(PAGE, encoding="utf-8").read(), re.M)''', "строка SRC — где угодно, не с начала строки"),
 ("C04", "docs/school/jobs/make_day.py", 'len(L) >= 2 and len(src) == 1 and src[0].endswith("/" + L[1]),', 'len(L) >= 2 and len(src) >= 1 and src[0].endswith("/" + L[1]),', "две строки SRC проходят"),
 ("C05", "docs/school/jobs/make_day.py", 'len(L) >= 2 and len(src) == 1 and src[0].endswith("/" + L[1]),', 'len(L) >= 2 and len(src) == 1 and L[1] in src[0],', "путь — подстрока SRC"),
 ("T01", "docs/school/jobs/school_day.sh", 'rm -rf "$ST" "$OUT/log.jsonl" "$OUT/log.jsonl.gz"; mkdir -p "$ST";', 'mkdir -p "$ST";', "повтор со следами прошлого прогона"),
 ("T02", "docs/school/jobs/school_day.sh", 'rm -rf "$ST" "$OUT/log.jsonl" "$OUT/log.jsonl.gz"; mkdir -p "$ST";', 'rm -rf "$OUT/log.jsonl" "$OUT/log.jsonl.gz"; mkdir -p "$ST";', "старый журнал в $ST остаётся"),
 ("T03", "docs/school/jobs/school_day.sh", '--prev "$PREVSUM" --days "$n" --json', '--prev "$PREVSUM" --json', "сводка без дней"),
 ("T04", "docs/school/jobs/school_day.sh", '--prev "$PREVSUM" --days "$n" --json', '--prev "$PREVSUM" --days 450 --json', "дни — постоянная 450"),
 ("T05", "docs/school/jobs/school_day.sh", ' \\\n         "kid/test_school_r3.py --all" "kid/test_school_retry_r3.py" "kid/test_school_r3fix.py --all"; do', '; do', "новые самопроверки не в задании"),
]
CHECKS = ["kid/test_school_r3fix.py", "kid/test_noah.py", "kid/test_noah_r1.py --all", "kid/test_noah_r2.py --all", "kid/test_school_boundary_r2.py",
          "docs/school/jobs/test_make_day.py --all", "kid/test_school_r2fix.py --all", "kid/test_school_r3.py --all", "kid/test_school_retry_r3.py"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")


def tree():
    t = tempfile.mkdtemp(prefix="mut_r3fix_")
    for d in ("kid", "docs/school", "apps/phone"): shutil.copytree(os.path.join(ROOT, d), os.path.join(t, d), ignore=shutil.ignore_patterns("__pycache__"))
    for d in ("gha_out", "gha_par", "tools", "reviewer"): os.symlink(os.path.join(ROOT, d), os.path.join(t, d))
    return t


def main():
    only = set(sys.argv[1].split(",")) if len(sys.argv) > 1 else None
    for name, f, a, b, what in M:
        src = open(os.path.join(ROOT, f), encoding="utf-8").read(); assert src.count(a) == 1, (name, src.count(a))
    for name, f, a, b, what in M:
        if only and name not in only: continue
        t = tree(); p = os.path.join(t, f); s = open(p, encoding="utf-8").read(); open(p, "w", encoding="utf-8").write(s.replace(a, b))
        killed_by = None; t0 = time.time()
        for c in CHECKS:
            r = subprocess.run([sys.executable] + c.split(" "), cwd=t, env=ENV, capture_output=True, text=True, timeout=1800)
            if r.returncode != 0: killed_by = c.split(" ")[0]; break
        print(f"{name} {'убит ' + killed_by if killed_by else 'ЖИВ'} ({time.time() - t0:.0f} с) — {what}", flush=True)
        shutil.rmtree(t, ignore_errors=True)


if __name__ == "__main__":
    main()
