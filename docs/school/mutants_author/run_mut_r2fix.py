"""Мутанты автора на правки по SCHOOL р2 (ворота 5; мои, до раунда SCHOOL р3). Запуск из корня: python3 docs/school/mutants_author/run_mut_r2fix.py
Каждый мутант — одна механическая правка в копии (песочница: kid/, docs/school/, apps/phone/index.html, gha_par/school_d0*.sh, gha_out — ссылкой),
затем kid/test_school_r2fix.py --all (с аргументами — только названные мутанты, лог log_r2fix_<имена>.txt). Мутант, живой на ней, гоняется ещё на всей самопроверке задания дня, которая его касается
(kid/test_noah_r1.py, kid/test_noah_r2.py). Итог — строка на мутанта в log_r2fix.txt."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
ROOT = os.getcwd(); SR, NO, MD, TP = "kid/school_read.py", "kid/noah.py", "docs/school/jobs/make_day.py", "docs/school/jobs/school_day.sh"
M = [
    ("A01", SR, "FRESH_SEED = 16122027", "FRESH_SEED = 16122026", "свежие наборы = основные"),
    ("A02", SR, "codes = SUBJ_CODES[max(SUBJ_CODES)]; r = np.random.default_rng(seed)", "codes = SUBJ_CODES[min(SUBJ_CODES)]; r = np.random.default_rng(seed)", "свежие — первого предмета"),
    ("A03", SR, 'res["kid_fresh"] = {"codes": codes, "over_len": [x["acc47"] - x["guess47_len"] for x in pf]}',
     'res["kid_fresh"] = {"codes": codes, "over_len": [x["acc47"] - x["guess47"] for x in pf]}', "свежие — слитое угадывание"),
    ("A04", SR, 'mastery = sb["min_over_len"] >= SWITCH["mastery_min"] - EPS and (fresh_min', 'mastery = sb["min_over_len"] >= SWITCH["mastery_min"] - EPS or (fresh_min', "освоение: или вместо и"),
    ("A05", SR, 'if fr and fr.get("codes") == SUBJ_CODES[cur] else None', "if fr else None", "свежие чужих кодов считаются"),
    ("A06", SR, 'fresh_min = min(fr["over_len"]) if', 'fresh_min = float(np.mean(fr["over_len"])) if', "свежие — среднее, а не минимум"),
    ("A07", SR, 'floor = {k: max([gr[f"subj{k}"]["over_len"]]', 'floor = {k: min([gr[f"subj{k}"]["over_len"]]', "пол — min(опора, уход)"),
    ("A08", SR, ') - GATE2["prev_subj_drop"] for k in SUBJ_CODES if k != cur}', ") for k in SUBJ_CODES if k != cur}", "пол без 0,02"),
    ("A09", SR, "if left and str(k) in left else []", "if left and k in left else []", "уровень ухода не находится (ключ-число)"),
    ("A10", SR, """left[str(psw["subject"])] = prev["end"]["kid"]["groups"][f"subj{psw['subject']}"]["over_len"]""",
     """left[str(max(SUBJ_CODES))] = prev["end"]["kid"]["groups"][f"subj{max(SUBJ_CODES)}"]["over_len"]""", "уход пишется под текущим предметом"),
    ("A11", SR, 'left = dict((prev or {}).get("subjects_left") or {})', "left = {}", "уровни ухода не переносятся"),
    ("A12", SR, 'if psw.get("switch") and (prev or {}).get("end"):', 'if psw.get("stall_today") and (prev or {}).get("end"):', "уход по застою дня, а не по смене"),
    ("A13", SR, '{"opened_day": b["day"] - b["sd"] + 1, "days": b["sd"]}', '{"opened_day": b["day"] - b["sd"], "days": b["sd"]}', "первый день на ступени на 1 раньше"),
    ("A14", SR, 'if b.get("sd") and b["stage"] == K.F - 1 else None', 'if b.get("sd") else None', "всего дней — и не на последней ступени"),
    ("A15", SR, 'all(gb[f"subj{k}"]["over_len"] >= floor[k] - EPS for k in floor)', 'all(gb[f"subj{k}"]["min_over_len"] >= floor[k] - EPS for k in floor)', "Г4п по минимуму"),
    ("A16", NO, 'paid = not SUBJ or meta["sd"] <= K.MAXSTAGE', "paid = True", "награда всегда"),
    ("A17", NO, 'paid = not SUBJ or meta["sd"] <= K.MAXSTAGE', 'paid = not SUBJ or meta["sd"] < K.MAXSTAGE', "срок 15 дней — без награды"),
    ("A18", NO, ', **({} if paid else {"no_reward": True})}', "}", "без пометки no_reward"),
    ("A19", NO, 'paid = not SUBJ or meta["sd"] <= K.MAXSTAGE', 'paid = meta["sd"] <= K.MAXSTAGE', "правило и без школы (не как kid2)"),
    ("A20", MD, 'want = v2 if os.path.exists(v2) else f"{p}/summary.json"', 'want = f"{p}/summary.json"', "пересчёт _v2 не нужен"),
    ("A21", MD, 'SUBJ == str(sw["subject"] + int(bool(sw["switch"])))', 'SUBJ == str(sw["subject"])', "смена предмета не учитывается"),
    ("A22", MD, "60 <= int(MIN) <= 155", "60 <= int(MIN) <= 170", "бюджет до 170"),
    ("A23", MD, "len(L) >= 2 and REF == L[0],", "len(L) >= 2,", "опора не сверяется"),
    ("A24", MD, "and (int(SUBJ) != int(y.group(1)) or g == yg),", ",", "новый рост при том же предмете"),
    ("A25", MD, """f"/{L[1]}'" in open(PAGE""", '"/" in open(PAGE', "страница не сверяется"),
    ("A26", MD, '(s["end"]["day"], s["end"]["stage"]) == (m["day"], m["stage"])', 's["end"]["day"] == m["day"]', "сводка того мозга — без урока"),
    ("A27", MD, "for k in g)\n", "for k in yg)\n", "рост проверяется по вчерашнему"),
    ("A28", TP, 'python3 noah.py 450 "../$OUT"', 'python3 noah.py 4000 "../$OUT"', "день снова по часам"),
    ("A29", TP, 'if [ "$n" -eq 450 ]', 'if [ "$n" -ge 1 ]', "любой день — полный"),
    ("A30", TP, '"$PREV" "$PREVSUM" "$REF" __SUBJ__ __GROWS__ __MIN__ | tee "$OUT/chain.txt"', '"$PREV" "$PREVSUM" "$REF" __SUBJ__ __GROWS__ __MIN__ || true', "цепочка не останавливает"),
    ("A31", TP, '"kid/test_school_r2fix.py --all"', '"kid/test_noah.py"', "моя самопроверка не в задании"),
    ("A32", TP, "sed 's/^school_d0*//'", "sed 's/^school_d//'", "номер дня с нулём (для make_day эквивалент: int('04') = 4)"),
    ("A33", TP, "sed 's/^school_d0*//'", "sed 's/^school_//'", "номер дня с буквой d"),
    ("A34", SR, 'sh.p = nets["kid"].ema', 'sh.p = nets["kid"].p', "тень = сырые веса"),
    ("A35", SR, 'sh = K.orient(K._net()(np.random.default_rng(0)))', 'sh = K._net()(np.random.default_rng(0))', "тень без порядка чтения msb"),
]
ENV = {k: v for k, v in os.environ.items() if not k.startswith(("NOAH_", "KID_"))}
ENV.update(OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1")


def sandbox():
    d = tempfile.mkdtemp(prefix="mut_r2fix_")
    shutil.copytree(os.path.join(ROOT, "kid"), os.path.join(d, "kid"), ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(ROOT, "docs", "school"), os.path.join(d, "docs", "school"))
    os.makedirs(os.path.join(d, "apps", "phone")); shutil.copy(os.path.join(ROOT, "apps", "phone", "index.html"), os.path.join(d, "apps", "phone"))
    os.makedirs(os.path.join(d, "gha_par"))
    for f in os.listdir(os.path.join(ROOT, "gha_par")):
        if f.startswith("school_d0"): shutil.copy(os.path.join(ROOT, "gha_par", f), os.path.join(d, "gha_par"))
    os.symlink(os.path.join(ROOT, "gha_out"), os.path.join(d, "gha_out"))
    return d


def run(m):
    mid, f, a, b, what = m; d = sandbox(); p = os.path.join(d, f); s = open(p, encoding="utf-8").read()
    if s.count(a) != 1: shutil.rmtree(d, ignore_errors=True); return (mid, what, "НЕ ПРИМЕНЁН", "")
    open(p, "w", encoding="utf-8").write(s.replace(a, b))
    r = subprocess.run([sys.executable, "kid/test_school_r2fix.py", "--all"], cwd=d, env=ENV, capture_output=True, text=True, timeout=1200)
    if r.returncode != 0:
        bad = [x.split(".")[0].replace("ПРОВАЛ ", "") for x in r.stdout.splitlines() if x.startswith("ПРОВАЛ")]
        shutil.rmtree(d, ignore_errors=True); return (mid, what, "убит", "test_school_r2fix: " + ",".join(bad))
    for t in ("kid/test_noah_r1.py", "kid/test_noah_r2.py"):
        r = subprocess.run([sys.executable, t, "--all"], cwd=d, env=ENV, capture_output=True, text=True, timeout=1800)
        if r.returncode != 0:
            bad = [x.split(".")[0].replace("ПРОВАЛ ", "") for x in r.stdout.splitlines() if x.startswith("ПРОВАЛ")]
            shutil.rmtree(d, ignore_errors=True); return (mid, what, "убит", f"{os.path.basename(t)}: " + ",".join(bad) + " (моя жива)")
    shutil.rmtree(d, ignore_errors=True); return (mid, what, "ЖИВ", "")


if __name__ == "__main__":
    only = sys.argv[1:]
    with ThreadPoolExecutor(4) as ex: res = list(ex.map(run, [m for m in M if not only or m[0] in only]))
    out = os.path.join(ROOT, "docs", "school", "mutants_author", "log_r2fix" + ("_" + "_".join(only) if only else "") + ".txt")
    with open(out, "w", encoding="utf-8") as fh:
        for mid, what, st, how in res:
            line = f"{mid}\t{st}\t{what}\t{how}"; print(line, flush=True); fh.write(line + "\n")
        alive = [x[0] for x in res if x[2] == "ЖИВ"]; na = [x[0] for x in res if x[2] == "НЕ ПРИМЕНЁН"]
        tail = f"итог: мутантов {len(res)}, убиты {len(res) - len(alive) - len(na)}, живы {len(alive)} {alive}, не применены {len(na)} {na}"
        print(tail); fh.write(tail + "\n")
