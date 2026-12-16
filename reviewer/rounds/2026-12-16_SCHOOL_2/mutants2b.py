"""Второй заход SCHOOL р2 — мутанты против моего же патча test_noah_r2.py (урок MEMORY: свой тест бить своими же новыми мутантами).
Формат — как в mutants2.py. Прогон: python3 mutants2b.py (только mine; самопроверки автора для этих не гоняю — заход проверяет мой патч)."""
import json, os, sys
NOAH, SR = "kid/noah.py", "kid/school_read.py"
M = [
    ("W01", NOAH, "if FINAL and st == K.F - 1:", "if FINAL and st == K.F - 1 and rng.random() < .9:", "лишний вызов потока и 10 % «нового» — ступени", {"final_only": True}),
    ("W02", NOAH, "fk = [new_task(rng, st, err) if", "fk = [new_task(rng, st, err[:st + 1]) if", "ошибка, обрезанная по ступени (ожидаю эквивалент на последней ступени)", {"final_only": True}),
    ("W03", SR, 'g["self_open_s"] = mean(range(min(stage, K.F - 1) + 1), "self17s")', 'g["self_open_s"] = mean(range(min(stage, K.F - 1)), "self17s")', "знаковый самообман без текущей ступени", {}),
    ("W04", SR, "return float(np.mean([np.bincount(y, minlength=K.C).max() / len(y) for y in ys]))", "return float(np.mean([np.bincount(y, minlength=K.C).max() / 200 for y in ys]))", "угадывание по длинам на 200 (ожидаю эквивалент: все длины по 200)", {}),
    ("W05", SR, 'd = sb["over_len"] - sa["over_len"]', 'd = abs(sb["over_len"] - sa["over_len"])', "падение — не застой (README: «падение — тоже застой»)", {}),
    ("W06", SR, '"reason": "освоение" if r["kid"]["per"][r["stage"]]["acc"] >= K.MASTER else "срок"', '"reason": "освоение" if r["kid"]["per"][r["stage"]]["acc"] >= K.MASTER - .05 else "срок"', "причина «освоение» с 0,85", {}),
]
if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import run_mutants2 as R
    if "--list" in sys.argv:
        print([(m[0], R.base(m[1]).count(m[2])) for m in M]); sys.exit(0)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results_wave2.jsonl")
    ids = [a for a in sys.argv[1:] if a.startswith("W")]
    for m in M:
        if ids and m[0] not in ids: continue
        r = R.one(m, ["mine"]); r.pop("author", None)
        open(out, "a").write(json.dumps(r, ensure_ascii=False) + "\n"); print(json.dumps(r, ensure_ascii=False)[:300], flush=True)
