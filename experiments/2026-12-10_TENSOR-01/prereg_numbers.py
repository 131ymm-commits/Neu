#!/usr/bin/env python3
"""Числа PREREG-TENSOR-01, которые считаются, а не измеряются (чек-лист PREPROMPT §5: «каждое число — из функции»).

1. Счёт плана: основные и запасные клетки по строкам, столбцы основных клеток (§2.3, ставка 6: «≥ 3 столбцов возможны
   только у √2, Ферма, Вильсона, КТО»).
2. Ставки по клеткам 19–42 (§9): сумма вероятностей и хвосты числа принятых клеток при независимых клетках — точное
   распределение суммы независимых бернуллиевых величин (свёртка), без Монте-Карло.

Запуск: python3 prereg_numbers.py   (из папки опыта; читает plan.json)
"""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent

# §9, ставки 19–42: «клетка принята к концу постройки» (записаны до первой строки кода клеток теста)
P_ACCEPT = {
    "S1": 0.85, "S2": 0.60, "S3": 0.60, "S4": 0.45,
    "F1": 0.85, "F2": 0.70, "F3": 0.60, "F4": 0.40,
    "W1": 0.60, "W2": 0.40, "W3": 0.45,
    "T1": 0.50, "T2": 0.35, "T3": 0.70,
    "C1": 0.80, "C2": 0.70, "C3": 0.65, "C4": 0.75,
    "A1": 0.55, "A2": 0.40, "A3": 0.30,
    "V1": 0.85, "V2": 0.55, "V3": 0.35,
}


def poisson_binomial(ps):
    dist = [1.0]
    for p in ps:
        new = [0.0] * (len(dist) + 1)
        for k, q in enumerate(dist):
            new[k] += q * (1 - p)
            new[k + 1] += q * p
        dist = new
    return dist


def main():
    plan = json.loads((HERE / "plan.json").read_text(encoding="utf-8"))
    core_ids = []
    print("строка: основные / запасные; столбцы основных")
    for row, v in plan["rows"].items():
        cells = v.get("cells", [])
        core = [c for c in cells if c.get("tier") == "core"]
        res = [c for c in cells if c.get("tier") != "core"]
        core_ids += [c["id"] for c in core]
        cols = sorted({c["column"] for c in core})
        print(f"  {row}: {len(core)} / {len(res)}; {len(cols)} — {', '.join(cols)}")
    print(f"всего основных {len(core_ids)}, запасных "
          f"{sum(len(v.get('cells', [])) for v in plan['rows'].values()) - len(core_ids)}")
    assert sorted(core_ids) == sorted(P_ACCEPT), "ставки по клеткам и основные клетки плана не совпадают"
    dist = poisson_binomial([P_ACCEPT[i] for i in core_ids])
    print(f"сумма вероятностей (ожидаемое M1 при независимости): {sum(P_ACCEPT.values()):.2f}")
    for t in (12, 16, 20):
        print(f"P(M1 >= {t}) при независимых клетках: {sum(dist[t:]):.3f}")


if __name__ == "__main__":
    main()
