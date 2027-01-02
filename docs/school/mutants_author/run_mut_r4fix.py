"""Мои мутанты правки по SCHOOL р4 № 2 (ворота 5): одна механическая правка верной реализации на мутанта.
Предмет — правило застоя по дням мер (kid/school_read.py: prev_stall, switch, summary) и цикл самопроверок шаблона дня.
Прогон — в копии дерева (kid/, docs/school/, apps/phone/; gha_out и gha_par — ссылками, только чтение): сначала моя
kid/test_school_r4fix.py, для выживших — остальные десять самопроверок задания дня, как в шаблоне. Убит — провал хотя бы одной.
Запуск из корня: python3 docs/school/mutants_author/run_mut_r4fix.py [имена через запятую]"""
import os, shutil, subprocess, sys, tempfile, time
ROOT = os.getcwd()
SR = "kid/school_read.py"
M = [  # (имя, файл, было, стало, что меняет)
 ("K01", SR, '"switch": switch(a, b, prev, n_days)', '"switch": switch(a, b, prev, life_days)', "порог — по --days, без него 0,01 (как до правки)"),
 ("K02", SR, '    assert got == list(range(a["day"] + 1, b["day"] + 1)), ("журнал не совпадает с днями мер начала и конца", a["day"], b["day"], len(got), got[:2], got[-2:])\n',
         '', "журнал с днями мер не сверяется"),
 ("K03", SR, 'assert got == list(range(a["day"] + 1, b["day"] + 1)), (', 'assert len(got) == b["day"] - a["day"], (', "сверка журнала — только по числу строк"),
 ("K04", SR, 'assert got == list(range(a["day"] + 1, b["day"] + 1)), (', 'assert sorted(set(got)) == list(range(a["day"] + 1, b["day"] + 1)), (', "сверка журнала — по множеству дней"),
 ("K05", SR, 'n_days = b["day"] - a["day"]; got', 'n_days = b["day"] - a["day"] + 1; got', "дней на один больше"),
 ("K06", SR, '    if not ("start" in prev and "end" in prev and ps.get("delta") is not None):', '    if True:', "застой вчера — всегда поле вчерашней сводки"),
 ("K07", SR, '    thr = SWITCH["stall_delta"] * n / SCHOOL_DAY\n', '    thr = SWITCH["stall_delta"]\n', "вчерашний порог — 0,01 при любой длине дня"),
 ("K08", SR, '    if ps.get("subject") != cur: return None, None', '    if not ps: return None, None', "застой вчера — и при другом предмете"),
 ("K09", SR, '    return bool(ps["delta"] < thr - EPS), {"from": "пересчёт"', '    return ps.get("stall_today"), {"from": "пересчёт"', "пересчёт пишется, а берётся поле"),
 ("K10", SR, ', "stall_threshold": thr, "stall_prev_rule": prev_rule}', ', "stall_threshold": thr}', "основание вчерашнего застоя не пишется"),
 ("K11", SR, 'n = prev["end"]["day"] - prev["start"]["day"]; assert n > 0', 'n = prev["end"]["day"] - prev["start"]["day"] - 1; assert n > 0', "вчера дней на один меньше"),
 ("K12", SR, '"delta": ps["delta"], "days": n, "threshold": thr, "stored": ps.get("stall_today")}', '"delta": ps["delta"], "days": n, "threshold": thr, "stored": None}', "поле вчерашней сводки не пишется"),
 ("K13", "docs/school/jobs/school_day.sh", ' \\\n         "kid/test_school_r4.py --all" "kid/test_school_r4fix.py --all"; do', '; do', "самопроверки р4 не в задании"),
 ("K14", "docs/school/jobs/school_day.sh", '"kid/test_school_r4.py --all" "kid/test_school_r4fix.py --all"; do', '"kid/test_school_r4fix.py --all"; do', "патч проверяющего р4 не в задании"),
 ("K15", SR, 'if sw[\'stall_prev_rule\'][\'from\'] == "пересчёт" else "") + ")")', 'if False else "") + ")")', "печать: основание пересчёта не пишется"),
]
CHECKS = ["kid/test_school_r4fix.py", "kid/test_noah.py", "kid/test_noah_r1.py --all", "kid/test_noah_r2.py --all", "kid/test_school_boundary_r2.py",
          "docs/school/jobs/test_make_day.py --all", "kid/test_school_r2fix.py --all", "kid/test_school_r3.py --all", "kid/test_school_retry_r3.py",
          "kid/test_school_r3fix.py --all", "kid/test_school_r4.py --all"]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(KID_CELL="gru", KID_LEN="7", KID_ORDER="msb", KID_DREAMFRESH="1", KID_EMA="0.999", KID_TASKS="matmul", KID_GROW="24",
           OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")


def tree():
    t = tempfile.mkdtemp(prefix="mut_r4fix_")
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
