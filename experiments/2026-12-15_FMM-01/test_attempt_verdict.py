"""FMM-01, попытка: самопроверка attempt.py (сиды) и attempt_verdict.py (Т1–Т3, «нет данных», интервалы) на заглушках.

Слова автора: «хм умножение больших матриц. давай пробовать». Числа-эталоны — посчитанные руками или опубликованные:
p Фишера 3 из 10 против 0 из 10 = C(10,3)/C(20,3) = 120/1140; 6 из 10 против 0 из 10 = C(10,6)/C(20,6) = 210/38760;
интервалы Ньюкомба (метод 10) и Уилсона — примеры Newcombe 1998 (по памяти; совпали с кодом в сессии 17.12):
56/70 − 48/80 → [0,0524; 0,3339]; 9/10 − 3/10 → [0,1705; 0,8090]; Уилсон 81/263 → [0,2553; 0,3662].
Запуск: python3 test_attempt_verdict.py → «всё прошло» или AssertionError.
"""
import copy, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import attempt as T  # noqa: E402
import attempt_verdict as V  # noqa: E402

Z95 = 1.959963984540054


def close(a, b, tol=5e-5):
    return abs(a - b) <= tol


def doc(branch, part, seeds, wins, dry=False, best_other=49):
    """Часть-заглушка: прогоны с лучшим 47 у сидов из wins, иначе best_other; всё остальное — годное."""
    recs = [{"branch": branch, "seed": s, "best": (47 if s in wins else best_other), "iters": 10**9, "truth": True} for s in seeds]
    return {"part": f"att_{branch}_{part}", "branch": branch, "dry": dry, "records": recs}


def stub(n, k, parts=2):
    """k — число прогонов ≤ 47 по ветвям; победы — первые k сидов ветви."""
    out = {}
    for b in sorted(T.BASE):
        allv = T.seeds_all(b, n)
        for j in range(parts):
            s = T.seeds_of(b, j, parts, n)
            out[f"/x/att_{b}_{j}.json"] = doc(b, j, s, set(allv[:k[b]]))
    return out


def tests(v):
    return {t["test"]: t for t in v["tests"]}


def main():
    # 1. эталоны p и интервалов
    assert close(V.p_greater(3, 10, 0, 10), 120 / 1140, 1e-12)
    assert close(V.p_greater(6, 10, 0, 10), 210 / 38760, 1e-12)
    assert close(V.p_greater(0, 10, 0, 10), 1.0, 1e-12)
    d, lo, hi = V.newcombe(56, 70, 48, 80, Z95); assert close(d, 0.2) and close(lo, 0.0524) and close(hi, 0.3339), (lo, hi)
    d, lo, hi = V.newcombe(9, 10, 3, 10, Z95); assert close(d, 0.6) and close(lo, 0.1705) and close(hi, 0.8090), (lo, hi)
    lo, hi = V.wilson(81, 263, Z95); assert close(lo, 0.2553) and close(hi, 0.3662), (lo, hi)

    # 2. сиды: части покрывают ветвь ровно один раз; сухой прогон — первые два сида части + 90 000
    for n in (10, 37, 150):
        for parts in range(1, 8):
            for b in T.BASE:
                got = [s for j in range(parts) for s in T.seeds_of(b, j, parts, n)]
                assert got == T.seeds_all(b, n), (n, parts, b)
    assert T.seeds_all("C", 3) == [8001, 8002, 8003] and T.seeds_all("E", 2) == [10001, 10002]
    assert T.seeds_of("A", 1, 2, 10, dry=True) == [96006, 96007]
    for bad in ((2, 2), (-1, 2)):
        try:
            T.seeds_of("A", bad[0], bad[1], 10); raise AssertionError("часть вне диапазона прошла")
        except ValueError:
            pass
    assert T.check_disjoint(1000) == 5000
    old = dict(T.BASE)
    for b, v in (("E", 95001), ("C", 5040), ("A", 7000)):  # сид пилота в сухом прогоне, сид пилота, сосед по ветви
        T.BASE[b] = v
        try:
            T.check_disjoint(10); raise AssertionError(f"пересечение не поймано: {b} {v}")
        except ValueError:
            pass
        T.BASE.clear(); T.BASE.update(old)
    for kw in ({"n": 1001}, {"n": 10, "P": {"budget": 10**9, "chunk": 10**5, "ladders": 10}}):
        try:
            T.check_disjoint(**kw); raise AssertionError(f"пересечение сидов не поймано: {kw}")
        except ValueError:
            pass

    # 3. вердикты на заглушке n = 10: C 6, A 0, B 1, D 3, E 0
    n = 10; K = {"A": 0, "B": 1, "C": 6, "D": 3, "E": 0}
    v = V.verdict(stub(n, K), alpha=0.01, n=n); t = tests(v)
    assert t["Т1"]["verdict"] == "подтверждено" and close(t["Т1"]["p"], 210 / 38760, 1e-12)
    assert t["Т2"]["verdict"] == "не подтверждено" and close(t["Т2"]["p"], 0.5, 1e-12)
    assert t["Т3"]["verdict"] == "не подтверждено" and close(t["Т3"]["p"], 120 / 1140, 1e-12)
    assert (t["Т1"]["k_arm"], t["Т1"]["n_arm"], t["Т1"]["k_base"], t["Т1"]["n_base"]) == (6, 10, 0, 10)
    assert (t["Т3"]["arm"], t["Т3"]["base"]) == ("D", "E") and (t["Т2"]["arm"], t["Т2"]["base"]) == ("B", "A")
    assert close(v["series_alpha_bonferroni"], 0.03, 1e-15) and v["candidates"] == []
    assert v["arms"]["C"]["le47"] == 6 and v["arms"]["C"]["le48"] == 6 and v["arms"]["C"]["median_best"] == 47 and v["arms"]["A"]["min_best"] == 49
    d, lo, hi = V.newcombe(6, 10, 0, 10, V.statistics.NormalDist().inv_cdf(0.99))
    assert close(t["Т1"]["diff"], d, 1e-12) and close(t["Т1"]["lo"], lo, 1e-12) and close(t["Т1"]["hi"], hi, 1e-12) and lo > 0
    # граница: p ровно α — «подтверждено»; чуть меньше α — «не подтверждено»
    pb = V.p_greater(6, 10, 0, 10)  # уровень — ровно вычисленное p, а не округлённая дробь
    assert tests(V.verdict(stub(n, K), alpha=pb, n=n))["Т1"]["verdict"] == "подтверждено"
    assert tests(V.verdict(stub(n, K), alpha=pb * (1 - 1e-9), n=n))["Т1"]["verdict"] == "не подтверждено"
    # 48 — не 47: прогон с лучшим 48 не идёт в долю ≤ 47, но идёт в ≤ 48
    s48 = stub(n, K); s48["/x/att_B_0.json"]["records"][-1]["best"] = 48
    v48 = V.verdict(s48, alpha=0.01, n=n); assert v48["arms"]["B"]["le47"] == 1 and v48["arms"]["B"]["le48"] == 2
    # кандидат ≤ 46
    sc = stub(n, K); sc["/x/att_D_1.json"]["records"][0]["best"] = 46
    vc = V.verdict(sc, alpha=0.01, n=n); assert vc["candidates"] == [{"branch": "D", "seed": T.seeds_of("D", 1, 2, n)[0], "best": 46}]
    assert vc["arms"]["D"]["le47"] == 4
    # кандидат с проваленной правдой — не кандидат (и ветвь — «нет данных»)
    sc["/x/att_D_1.json"]["records"][0]["truth"] = False
    vc = V.verdict(sc, alpha=0.01, n=n); assert vc["candidates"] == [] and tests(vc)["Т3"]["verdict"] == "нет данных"

    # 4. «нет данных»: порча ветви A гасит Т1 и Т2, но не Т3; порча D — только Т3
    def broken(f, fix):
        s = stub(n, K); fix(s[f]); return tests(V.verdict(s, alpha=0.01, n=n))
    spoil = [
        lambda d: d["records"][0].update(truth=False),
        lambda d: d["records"][0].update(iters=10**9 - 1),
        lambda d: d["records"][0].update(iters=10**9 + 1),
        lambda d: d["records"][0].update(error="сбой"),
        lambda d: d["records"][0].update(branch="B"),
        lambda d: d.update(dry=True),
        lambda d: d.pop("dry"),
        lambda d: d.update(branch="B"),
        lambda d: d["records"].pop(),
        lambda d: d["records"].append(copy.deepcopy(d["records"][0])),
        lambda d: d["records"][0].update(seed=d["records"][0]["seed"] + 5000),
        lambda d: d["records"][0].pop("truth"),
    ]
    for i, fix in enumerate(spoil):
        t = broken("/x/att_A_0.json", fix)
        assert t["Т1"]["verdict"] == "нет данных" and t["Т2"]["verdict"] == "нет данных" and t["Т3"]["verdict"] != "нет данных", i
        assert t["Т1"]["p"] is None and t["Т1"]["lo"] is None
        t = broken("/x/att_D_1.json", fix)
        assert t["Т3"]["verdict"] == "нет данных" and t["Т1"]["verdict"] == "подтверждено", i
    # недостающая часть ветви E — Т3 «нет данных»
    s = stub(n, K); s.pop("/x/att_E_1.json"); assert tests(V.verdict(s, alpha=0.01, n=n))["Т3"]["verdict"] == "нет данных"
    # часть D, положенная дважды под другим именем, — сид повторён
    s = stub(n, K); s["/y/att_D_1.json"] = copy.deepcopy(s["/x/att_D_1.json"]); assert tests(V.verdict(s, alpha=0.01, n=n))["Т3"]["verdict"] == "нет данных"
    # n регистрации другое — «нет данных» у всех
    assert all(x["verdict"] == "нет данных" for x in V.verdict(stub(n, K), alpha=0.01, n=12)["tests"])
    # уровень не задан или вне (0; 0,5)
    for a in (None, 0, 0.5):
        try:
            V.verdict(stub(n, K), alpha=a, n=n) if a is not None else V.verdict(stub(n, K), n=n)
            if a is None and V.ALPHA is not None:
                continue
            raise AssertionError(f"уровень {a} прошёл")
        except ValueError:
            pass
    # 5. main() обвязки — с поддельным бегуном и без сборки flip.c
    import json, tempfile, subprocess as sp
    old_run, old_runners, old_n = sp.run, dict(T.X.RUNNERS), T.N_ARM
    seen = []

    def fake(b, fail=None):
        def r(exe, s, P, work):
            seen.append((b, s, P["budget"]))
            if s == fail:
                raise RuntimeError("сбой")
            return {"branch": b, "seed": s, "best": 49, "iters": P["budget"], "truth": True, "first48": None,
                    "frac_iso_checkpoints": 0.5, "end_isolated": False, "best_pairs": 1}
        return r
    try:
        T.subprocess.run = lambda *a, **k: None
        T.N_ARM = 10
        for dry in (False, True):
            d = tempfile.mkdtemp(); seen.clear()
            T.X.RUNNERS["C"] = fake("C")
            try:
                T.main(["C", "1", "3", d, "--workers", "2"] + (["--dry"] if dry else []))
            except SystemExit as e:
                assert e.code == 0, e.code
            doc = json.load(open(os.path.join(d, "att_C_1.json")))
            want = T.seeds_of("C", 1, 3, 10, dry=dry)
            assert doc["seeds"] == want and [r["seed"] for r in doc["records"]] == want and sorted(s for _, s, _ in seen) == want
            assert doc["dry"] is dry and doc["branch"] == "C" and doc["part_index"] == 1 and doc["parts"] == 3 and doc["n_arm"] == 10
            assert doc["params"] == (T.X.DRYP if dry else T.X.REAL) and all(b == (T.X.DRYP if dry else T.X.REAL)["budget"] for _, _, b in seen)
            assert doc["summary"]["truth"] is True and doc["part"] == "att_C_1"
        # сбой одного прогона — выход 1 и правда части провалена
        d = tempfile.mkdtemp(); T.X.RUNNERS["A"] = fake("A", fail=T.seeds_of("A", 0, 2, 10)[1])
        try:
            T.main(["A", "0", "2", d]); raise AssertionError("выход 0 при сбое прогона")
        except SystemExit as e:
            assert e.code == 1, e.code
        doc = json.load(open(os.path.join(d, "att_A_0.json")))
        assert doc["summary"]["truth"] is False and sum("error" in r for r in doc["records"]) == 1
        # пересекающиеся сиды — main не идёт
        old = dict(T.BASE); T.BASE["C"] = 7001
        try:
            T.main(["C", "0", "1", tempfile.mkdtemp()]); raise AssertionError("main пошёл при пересечении сидов")
        except ValueError:
            pass
        except SystemExit as e:  # выход из main — значит, прогоны шли: ошибка, а не тихий конец самопроверки
            raise AssertionError(f"main пошёл при пересечении сидов (выход {e.code})")
        finally:
            T.BASE.clear(); T.BASE.update(old)
        # N_ARM не задан — выход 1
        T.N_ARM = None
        try:
            T.main(["C", "0", "1", tempfile.mkdtemp()]); raise AssertionError("main пошёл без N_ARM")
        except SystemExit as e:
            assert e.code == 1
    finally:
        T.subprocess.run = old_run; T.X.RUNNERS.clear(); T.X.RUNNERS.update(old_runners); T.N_ARM = old_n
    print("всё прошло")


if __name__ == "__main__":
    main()
