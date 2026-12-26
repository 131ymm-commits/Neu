#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ORBIT-01: параметры разбора со сдвинутым порогом «решено» — для чувствительности K1–K8 к порогу T ± 50.

Запуск: python3 sens_params.py <params_test.json> <сдвиг> <params.json>
Меняется только T; в файл пишется T_shift. Разбор со сдвинутым порогом — описание: вердикты опыта выносит разбор
с порогом регистрации.
"""
import json
import sys


def main():
    p = json.load(open(sys.argv[1], encoding="utf-8"))
    shift = float(sys.argv[2])
    p["T_registered"] = p["T"]
    p["T"] = p["T"] + shift
    p["T_shift"] = shift
    with open(sys.argv[3], "w", encoding="utf-8") as f:
        json.dump(p, f, ensure_ascii=False, indent=1)
    print("порог %g -> %g" % (p["T_registered"], p["T"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
