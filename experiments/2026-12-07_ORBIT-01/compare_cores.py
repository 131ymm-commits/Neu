#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: сверка двух счётов одного плана — первого (ядро до правки расходимости, ERRORS № 361) и повторного.

Запуск: python3 compare_cores.py <out.json> <папки первого счёта…> -- <папки повторного счёта…>
Вопрос один: изменила ли правка ядра что-нибудь, кроме прогонов, которые уходили в переполнение.
Наград скрипт не печатает и не пишет: только счёт совпавших и несовпавших прогонов по частям и модель процессора
каждой части. Побитовое совпадение счёта на разных процессорах не обещано, поэтому несовпадения читаются вместе
с моделью процессора. Сверка описательная: код выхода 1 — только если входа нет.
"""
import glob
import json
import math
import os
import sys


def cpu_of(d):
    p = os.path.join(d, "machine.txt")
    if not os.path.exists(p):
        return None
    for line in open(p, encoding="utf-8"):
        if "Model name" in line:
            return line.split(":", 1)[1].strip()
    return None


def load(dirs):
    """id прогона -> запись; часть -> процессор; счёт записей с ошибкой прогона."""
    runs, cpu, errors, core = {}, {}, 0, set()
    for d in dirs:
        for path in sorted(glob.glob(os.path.join(d, "runs_part*.json"))):
            doc = json.load(open(path, encoding="utf-8"))
            part = doc.get("part", [None])[0]
            cpu[part] = cpu_of(d)
            core.add(doc.get("core_sha256"))
            for r in doc.get("runs", []):
                if "run_error" in r:
                    errors += 1
                    continue
                r["_part"] = part
                runs[r["id"]] = r
    return runs, cpu, errors, sorted(c for c in core if c)


def bad_rho(r):
    return any(v is None or not math.isfinite(v) for v in r.get("rho", []))


def kind(o, n):
    if o["theta_sha"] == n["theta_sha"] and o["eval"] == n["eval"] and o["diverged_at"] == n["diverged_at"]:
        return "same"
    if n["diverged_at"] is not None and (o["diverged_at"] is None or o["diverged_at"] > n["diverged_at"]):
        # повторный счёт остановил прогон раньше: это и есть правка (переполнение квадратов норм при конечных весах)
        return "stopped_earlier_by_fix"
    return "differs"


def main():
    args = sys.argv[1:]
    if "--" not in args or len(args) < 4:
        print(__doc__)
        return 1
    out = args[0]
    old_dirs, new_dirs = args[1:args.index("--")], args[args.index("--") + 1:]
    old, cpu_old, err_old, core_old = load(old_dirs)
    new, cpu_new, err_new, core_new = load(new_dirs)
    if not old or not new:
        print("нет входа: первый счёт %d прогонов, повторный %d" % (len(old), len(new)))
        return 1
    parts = {}
    for rid in sorted(set(old) & set(new)):
        o, n = old[rid], new[rid]
        p = parts.setdefault(n["_part"], {"same": 0, "stopped_earlier_by_fix": 0, "differs": 0,
                                          "differs_with_old_bad_rho": 0, "differs_cond": {}})
        k = kind(o, n)
        p[k] += 1
        if k == "differs":
            if bad_rho(o):
                p["differs_with_old_bad_rho"] += 1
            p["differs_cond"][n["cond"]] = p["differs_cond"].get(n["cond"], 0) + 1
    for part, p in parts.items():
        p["cpu_first"], p["cpu_repeat"] = cpu_old.get(part), cpu_new.get(part)
        p["same_cpu"] = p["cpu_first"] is not None and p["cpu_first"] == p["cpu_repeat"]

    def total(sel):
        return {k: sum(p[k] for p in sel) for k in ("same", "stopped_earlier_by_fix", "differs", "differs_with_old_bad_rho")}

    res = {"script": "experiments/2026-12-07_ORBIT-01/compare_cores.py",
           "core_first": core_old, "core_repeat": core_new,
           "runs_first": len(old), "runs_repeat": len(new), "runs_in_both": len(set(old) & set(new)),
           "run_errors_first": err_old, "run_errors_repeat": err_new,
           "only_in_repeat": len(set(new) - set(old)), "only_in_first": len(set(old) - set(new)),
           "first_runs_with_nonfinite_rho": sum(1 for r in old.values() if bad_rho(r)),
           "repeat_runs_with_nonfinite_rho": sum(1 for r in new.values() if bad_rho(r)),
           "total": total(parts.values()),
           "total_same_cpu_parts": total([p for p in parts.values() if p["same_cpu"]]),
           "total_other_cpu_parts": total([p for p in parts.values() if not p["same_cpu"]]),
           "parts_same_cpu": sum(1 for p in parts.values() if p["same_cpu"]), "parts": len(parts),
           "by_part": {str(k): parts[k] for k in sorted(parts)},
           "note": "same — хеш итоговых весов, кривая правды и поколение остановки совпали бит в бит; "
                   "stopped_earlier_by_fix — повторный счёт записал расходимость там, где первый шёл дальше; "
                   "differs — остальное (читать вместе с моделью процессора части)"}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("сверка счётов: общих прогонов %d; совпало %d, остановлено правкой раньше %d, расходятся %d; "
          "частей на том же процессоре %d из %d -> %s"
          % (res["runs_in_both"], res["total"]["same"], res["total"]["stopped_earlier_by_fix"], res["total"]["differs"],
             res["parts_same_cpu"], res["parts"], out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
