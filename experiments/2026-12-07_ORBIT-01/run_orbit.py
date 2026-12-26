#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: исполнитель части плана.

Запуск: python3 run_orbit.py <plan.json> <папка вывода> --part I/K [--workers N]
План — список прогонов (make_plan.py). Часть I из K — прогоны тех сидов, чей номер даёт остаток I при делении на K:
все условия одного сида считаются на одной машине (точные тождества сравнивают пары одного сида, а побитовое
совпадение счёта на разных процессорах не обещано).
Вывод: <папка>/runs_part<I>of<K>.json. Поля верхнего уровня commit, error, versions, seconds читает tools/raw_status.py;
остальное до анализа не смотрится.
Продолжение с места: готовый файл той же части того же плана (совпал sha256 плана и ядра, error пуст) не пересчитывается.
Ошибка прогона (любое исключение) не теряется: файл пишется с непустым error и пометкой partial, код выхода 1.
Расходимость весов ошибкой не считается: прогон записан с diverged_at, итог такого прогона — «не решено».
"""
import hashlib
import json
import math
import multiprocessing as mp
import os
import platform
import subprocess
import sys
import time
import traceback

import numpy as np

import orbit_core as oc

HERE = os.path.dirname(os.path.abspath(__file__))


def sha_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()


def commit_id():
    c = os.environ.get("GITHUB_SHA")
    if c:
        return c
    try:
        return subprocess.check_output(["git", "-C", HERE, "rev-parse", "HEAD"], text=True).strip() + " (локально)"
    except Exception:  # вне репозитория
        return "нет"


def r6(x):
    """Семь значащих цифр; не число (нет значения, nan, бесконечность) -> None."""
    return None if x is None or not math.isfinite(x) else float("%.7g" % x)


def part_of(item, k):
    """Номер части прогона: по сиду, а не по месту в плане (все условия одного сида — в одной части)."""
    return int(item["seed"]) % k


def one(item):
    """Один прогон плана -> запись результата (без весов: только их хеш в канонической точке орбиты)."""
    try:
        cfg = item["cfg"]
        res = oc.run(cfg, int(item["seed"]))
        lam = float(cfg.get("lam", 1.0))
        canon = oc.t_scale(res["theta"], 1.0 / lam) if cfg["transform"] == "scale" else res["theta"]
        rec = res["rec"]
        out = {"id": item["id"], "seed": int(item["seed"]), "cond": item["cond"], "hp": item.get("hp", ""),
               "arm": cfg["arm"], "act": cfg["act"], "transform": cfg["transform"], "lam": lam,
               "sigma": cfg["sigma"], "alpha": cfg["alpha"],
               "g": rec["g"], "eval": [r6(v) for v in rec["eval"]], "train": [r6(v) for v in rec["train"]],
               "rho": [r6(v) for v in rec["rho"]],
               "ln_norm": [r6(0.5 * (math.log(a) + math.log(b))) for a, b in zip(rec["n_in"], rec["n_out"])],
               "diverged_at": res["diverged_at"], "theta_sha": oc.theta_sha(canon), "seconds": res["seconds"]}
        if cfg["arm"] == "diag":
            out["sig_ratio"] = [r6(v) for v in rec["sig_ratio"]]
        return out
    except Exception:  # любая ошибка прогона идёт в поле error файла
        return {"id": item.get("id"), "run_error": traceback.format_exc(limit=4)}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    opts = sys.argv[1:]
    plan_path, out_dir = args[0], args[1]
    part = opts[opts.index("--part") + 1] if "--part" in opts else "0/1"
    workers = int(opts[opts.index("--workers") + 1]) if "--workers" in opts else 1
    i, k = (int(v) for v in part.split("/"))
    if not (k >= 1 and 0 <= i < k):
        print("плохая часть:", part)
        return 2
    plan_sha = sha_file(plan_path)
    core_sha = sha_file(os.path.join(HERE, "orbit_core.py"))
    plan = json.load(open(plan_path, encoding="utf-8"))
    items = [it for it in plan["runs"] if part_of(it, k) == i]
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "runs_part%dof%d.json" % (i, k))
    if os.path.exists(out_path):
        try:
            old = json.load(open(out_path, encoding="utf-8"))
            if (old.get("error") is None and old.get("plan_sha256") == plan_sha and old.get("core_sha256") == core_sha
                    and len(old.get("runs", [])) == len(items)):
                print("готово раньше, пропуск:", out_path)
                return 0
        except Exception:  # битый файл пересчитывается
            pass
    t0 = time.time()
    if workers > 1 and len(items) > 1:
        with mp.Pool(workers) as pool:
            res = pool.map(one, items, chunksize=1)
    else:
        res = [one(it) for it in items]
    bad = [r for r in res if "run_error" in r]
    out = {"commit": commit_id(),
           "error": None if not bad else "%d из %d прогонов с ошибкой; первая: %s" % (
               len(bad), len(res), bad[0]["run_error"].strip().splitlines()[-1][:200]),
           "versions": {"python": platform.python_version(), "numpy": np.__version__},
           "seconds": round(time.time() - t0, 1),
           "stage": plan.get("stage"), "part": [i, k], "workers": workers, "plan_sha256": plan_sha,
           "core_sha256": core_sha, "partial": bool(bad), "runs_planned": len(items), "runs": res}
    tmp = out_path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, out_path)
    print("часть %d/%d: прогонов %d, с ошибкой %d, %.1f с -> %s" % (i, k, len(res), len(bad), out["seconds"], out_path))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
