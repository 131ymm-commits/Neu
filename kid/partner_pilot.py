"""SOCIAL-3, сводка пилота и сухого прогона (сиды вне 0–11): динамика детства и новых уроков по ветвям, время, и проверки цепочки
(по проверке кода до запуска, docs/2026-12-15_kid_partner.md, «Проверка кода», п. 10):
- отпечаток детства (child_sha) — одинаков ли у всех ветвей сида и на каких процессорах;
- точка 0: у ветвей, сохраняющих функцию (grow*, see100), ответ на новых задачах в точке 0 — ответ одного A (входы b с нулевыми весами),
  значит new_in в точке 0 одинаков при одном детстве; старые 1–7 в точке 0 — как в конце детства;
- preserve (если есть в json): наибольшее |ΔP| и число смен ответа на старых задачах при сборке;
- сверка с архивом лестницы SOCIAL-2 при бюджете M (gha_out/klev_<ветвь>_M, 12 сидов): заместители scratch — solo_M,
  scratchcells и cells — cellsd_M, cellscut — cellscut_M, talk — talk_M, cut — cut_M; попадает ли пилот в размах сидов архива.
Только отладка цепочки: форму кривой и выбор по одному сиду не выводить (CLAUDE.md, «Пилот и мощность»).
python3 kid/partner_pilot.py <папка> [<папка> ...] [--archive gha_out]"""
import glob, json, os, sys
import numpy as np
m = lambda x: float(np.mean(x))
ARCH = {"scratch": "solo_M", "scratchcells": "cellsd_M", "cells": "cellsd_M", "cellscut": "cellscut_M", "talk": "talk_M", "cut": "cut_M"}
SAME0 = ("grow100", "grow95", "grow90", "grow75", "grow50", "grow0", "see100")


def cpu_of(folder, d):
    if d.get("cpu"): return d["cpu"]
    f = os.path.join(folder, "revision.txt")
    if os.path.exists(f):
        for l in open(f):
            if "Model name" in l: return l.split(":", 1)[1].strip()
    return None


def per_file(d):
    c = d["curve"]; ch = d["child"]; last = c[-1]
    bad = any(not np.isfinite(m(x[k])) for x in c for k in x if isinstance(x[k], list) and k not in ("new_len", "new_len_full"))
    print(f'{d["arm"]:12s} сид {d["seed"]:2d} параметров {d["params"]:6d}  всего {last.get("sec", 0) / 60:6.1f} мин' + ("  NaN!" if bad else ""))
    if ch: print("  детство, старые 1–7: " + " ".join(f'{m(x["old_in"]):.3f}' for x in ch) + f'  | 10 цифр {m(ch[-1]["old_ood"]):.3f}')
    print("  новые 1–7 по точкам: " + " ".join(f'{m(x["new_in"]):.3f}' for x in c))
    print("  старые 1–7 по точкам: " + " ".join(f'{m(x["old_in"]):.3f}' for x in c))
    print("  последняя точка: " + ", ".join(f"{k} {m(v):.3f}" for k, v in last.items() if isinstance(v, list) and k not in ("new_len", "new_len_full")))
    print("  по задачам (новые 1–7): " + ", ".join(f"{n} {x:.3f}" for n, x in zip(d["new"], last["new_in"])))


def archive(root, name):
    fs = sorted(glob.glob(os.path.join(root, f"klev_{name}", f"{name}_s*.json")))
    return [m(json.load(open(f))["curve"][-1]["in"]) for f in fs]


def main(argv):
    root = "gha_out"
    if "--archive" in argv: i = argv.index("--archive"); root = argv[i + 1]; argv = argv[:i] + argv[i + 2:]
    runs = []
    for folder in argv:
        for f in sorted(glob.glob(os.path.join(folder, "*_s*.json"))):
            d = json.load(open(f)); d["_cpu"] = cpu_of(folder, d); d["_job"] = os.path.basename(os.path.normpath(folder)); runs.append(d); per_file(d)
    print("\n== Проверки цепочки")
    for s in sorted({d["seed"] for d in runs}):
        R = [d for d in runs if d["seed"] == s]; groups = {}
        for d in R:
            if d.get("child_sha"): groups.setdefault(d["child_sha"], []).append(d)
        print(f"сид {s}: отпечатков детства {len(groups)}" + ("" if len(groups) <= 1 else " — ДЕТСТВО РАСХОДИТСЯ между заданиями"))
        for h, ds in groups.items():
            print(f"  {h[:12]}: " + ", ".join(f'{d["arm"]} ({d["_job"]}; {d["_cpu"]})' for d in ds))
            z = {d["arm"]: m(d["curve"][0]["new_in"]) for d in ds if d["arm"] in SAME0}
            if z: print(f"    точка 0, новые 1–7 у {', '.join(z)}: " + ("одинаковы" if len(set(round(x, 9) for x in z.values())) == 1 else "РАЗНЫЕ") + f" ({min(z.values()):.4f}…{max(z.values()):.4f})")
            o = {d["arm"]: (m(d["curve"][0]["old_in"]), m(d["child"][-1]["old_in"])) for d in ds if d["arm"] in SAME0 and d["child"]}
            if o: print("    точка 0, старые 1–7 против конца детства: " + ("совпадают" if all(abs(a - b) < 1e-12 for a, b in o.values()) else "РАСХОДЯТСЯ: " + str(o)))
            p = {d["arm"]: d["preserve"] for d in ds if d.get("preserve")}
            if p: print("    preserve (|ΔP| / смен ответа): " + ", ".join(f'{a} {x["maxdp"]:.1e}/{x["flips"]}' for a, x in p.items()))
        print("  время, мин: " + ", ".join(f'{d["arm"]} {d["curve"][-1].get("sec", 0) / 60:.1f}' for d in R))
        for d in R:
            if d["arm"] in ARCH:
                a = archive(root, ARCH[d["arm"]]); x = m(d["curve"][-1]["new_in"])
                if a: print(f'  архив: {d["arm"]} {x:.4f} против {ARCH[d["arm"]]} (сидов {len(a)}: {min(a):.4f}…{max(a):.4f}, среднее {m(a):.4f})'
                            + (" — в размахе" if min(a) <= x <= max(a) else " — ВНЕ размаха"))


if __name__ == "__main__":
    main(sys.argv[1:])
